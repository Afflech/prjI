"""Gọi LLM: sinh câu trả lời từ câu hỏi + các đoạn tài liệu, và (với Gemini) đọc file PDF.

Chọn provider bằng biến môi trường LLM_PROVIDER:
  - mock   (mặc định): không gọi AI, ghép lại các đoạn trích -> chạy offline, dùng để test/demo.
  - gemini           : gọi Gemini REST API, cần GEMINI_API_KEY.
Nếu chọn gemini mà cấu hình sai hoặc gọi lỗi thì báo lỗi, KHÔNG âm thầm quay về mock.
"""

import base64
import json
import os
import re
import time
import urllib.error
import urllib.request

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
NO_EVIDENCE = "Không tìm thấy đoạn nào liên quan trong các nguồn đang bật."

RETRY_CODES = (429, 500, 503)  # lỗi tạm thời: gửi quá nhanh / server lỗi / server quá tải -> thử lại được
MAX_ATTEMPTS = 3
MAX_WAIT_SECONDS = 65  # Gemini bảo chờ lâu hơn mức này (vd hết lượt theo giờ) thì báo lỗi luôn, khỏi treo
ERROR_MESSAGES = {  # đổi mã HTTP sang câu dễ hiểu để hiện lên giao diện
    400: "yêu cầu không hợp lệ hoặc API key sai",
    403: "API key không có quyền",
    404: "sai tên model",
    429: "vượt giới hạn lượt gọi, thử lại sau",
    500: "server lỗi tạm thời, thử lại sau ít phút",
    503: "server đang quá tải, thử lại sau ít phút",
}

READ_PDF_PROMPT = (
    "Đây là một tài liệu học tập (thường là slide bài giảng). Với MỖI trang, hãy chép lại toàn bộ chữ "
    "trên trang, viết công thức dạng chữ (ví dụ: E_b/N_0, cos(2*pi*f0*t)), và mô tả ngắn gọn ý nghĩa của "
    "hình, đồ thị, sơ đồ, bảng (hình vẽ gì, trục là gì, cho thấy điều gì). Giữ nguyên ngôn ngữ của tài liệu. "
    'Trả về JSON dạng [{"page": 1, "text": "..."}, ...], đánh số trang từ 1 theo thứ tự trong file.'
)


def provider() -> str:
    return os.environ.get("LLM_PROVIDER", "mock").strip().lower()


# ---------- Trả lời câu hỏi ----------

def generate_answer(question: str, chunks: list[dict]) -> tuple[str, list[dict]]:
    """Trả về (câu trả lời, các citation thực sự được dùng). Lỗi -> RuntimeError (API trả 502)."""
    if not chunks:
        return NO_EVIDENCE, []  # không có tài liệu liên quan thì khỏi gọi AI, đỡ tốn lượt free

    name = provider()
    if name == "mock":
        return mock_answer(chunks), chunks
    if name == "gemini":
        answer = gemini_generate([{"text": build_prompt(question, chunks)}])
        return keep_cited(answer.replace("**", ""), chunks)  # model đôi khi vẫn in đậm kiểu Markdown -> bỏ
    raise RuntimeError(f"LLM_PROVIDER không hợp lệ: {name}")


def mock_answer(citations: list[dict]) -> str:
    """Trả lời giả: ghép phần đầu của 2 đoạn trích tốt nhất (cắt 200 ký tự cho dễ đọc)."""
    return "Theo tài liệu: " + " ... ".join(c["quote"][:200] for c in citations[:2])


def build_prompt(question: str, chunks: list[dict]) -> str:
    """Prompt: đưa các đoạn tài liệu đã đánh số, yêu cầu trả lời theo tài liệu và ghi nguồn [n]."""
    sources = "\n".join(
        f"[{i}] {c['source_title']}" + (f" (trang {c['page']})" if c["page"] else "") + f": {c['quote']}"
        for i, c in enumerate(chunks, start=1)
    )
    return (
        "Bạn là trợ lý học tập, giúp sinh viên hiểu tài liệu của họ. Dưới đây là các đoạn tài liệu đã "
        "đánh số. Trả lời bằng ngôn ngữ của câu hỏi, rõ ràng, có giải thích.\n"
        "- Đi thẳng vào nội dung, không mở đầu bằng lời chào hay lời chúc.\n"
        "- Trình bày dạng văn bản thuần, KHÔNG dùng Markdown (không **, #). Mỗi ý một dòng; "
        "danh sách bắt đầu bằng '- ' hoặc '1. '; ý con thụt vào 4 dấu cách; giữa các phần để một dòng trống. "
        "Công thức toán viết bằng LaTeX đặt trong $...$, ví dụ $E_b/N_0$, $\\cos(2\\pi f_0 t)$; công thức dài "
        "để riêng một dòng trong $$...$$. Không ghi số nguồn [n] bên trong công thức.\n"
        "- Dựa vào tài liệu là chính, ghi nguồn cuối mỗi ý bằng số trong ngoặc vuông, ví dụ [3]. "
        "Mỗi ý chỉ ghi 1-2 nguồn tiêu biểu nhất, không liệt kê dài như [3][4][5][6].\n"
        "- Nếu cần giải thích thêm kiến thức không có trong tài liệu, nói rõ đó là kiến thức bổ sung "
        "và không ghi số nguồn cho phần đó.\n"
        "- Câu chào hỏi hoặc câu không liên quan tới tài liệu thì trả lời ngắn, không cần nguồn.\n\n"
        f"Tài liệu:\n{sources}\n\nCâu hỏi: {question}"
    )


def keep_cited(answer: str, chunks: list[dict]) -> tuple[str, list[dict]]:
    """Chỉ giữ các đoạn được model nhắc tới, đánh số lại 1, 2, 3... theo thứ tự xuất hiện.

    Ví dụ gửi 80 đoạn, model ghi "[12] ... [40][12]" -> trả "[1] ... [2][1]" và 2 citation.
    """
    used: list[int] = []  # số thứ tự gốc (1..len) theo thứ tự xuất hiện trong câu trả lời

    def renumber(match: re.Match) -> str:
        numbers = []
        for part in match.group(1).split(","):
            n = int(part)
            if not 1 <= n <= len(chunks):
                continue  # model bịa ra số không tồn tại -> bỏ
            if n not in used:
                used.append(n)
            numbers.append(f"[{used.index(n) + 1}]")
        return "".join(numbers)

    text = re.sub(r"\[(\d+(?:\s*,\s*\d+)*)\]", renumber, answer)  # bắt cả [3] và [3, 7]
    return text, [chunks[n - 1] for n in used]


# ---------- Đọc PDF bằng Gemini (đọc được cả hình, công thức) ----------

def gemini_read_pdf(data: bytes) -> list[tuple[int, str]]:
    """Gửi một file PDF (nhỏ, vài trang) cho Gemini, nhận lại nội dung từng trang (kể cả mô tả hình)."""
    pdf = {"inline_data": {"mime_type": "application/pdf", "data": base64.b64encode(data).decode()}}
    raw = gemini_generate([pdf, {"text": READ_PDF_PROMPT}], timeout=180, json_output=True)
    try:
        pages = [(int(item["page"]), str(item["text"])) for item in json.loads(raw)]
    except (ValueError, KeyError, TypeError):
        raise RuntimeError("Gemini: đọc PDF trả về dữ liệu không đúng định dạng")
    return [(page, text) for page, text in pages if text.strip()]


# ---------- Gọi Gemini REST API ----------

def gemini_generate(parts: list[dict], timeout: int = 60, json_output: bool = False) -> str:
    """Gọi Gemini generateContent bằng thư viện chuẩn urllib (không cần SDK), trả về text."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Gemini: thiếu GEMINI_API_KEY")
    model = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-3.6-flash"

    body = {"contents": [{"parts": parts}]}
    if json_output:  # yêu cầu model chỉ trả JSON, không kèm lời dẫn
        body["generationConfig"] = {"responseMimeType": "application/json"}
    request = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=json.dumps(body).encode("utf-8"),
        # Gửi key qua header thay vì query string để key không lộ trong URL/log.
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    data = send_with_retry(request, timeout)

    try:
        text = "".join(part.get("text", "") for part in data["candidates"][0]["content"]["parts"]).strip()
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("Gemini: trả về dữ liệu không đúng định dạng")
    if not text:  # bị chặn giữa chừng -> không lưu tin nhắn trống vào lịch sử
        raise RuntimeError("Gemini: trả về câu trả lời rỗng")
    return text


def send_with_retry(request: urllib.request.Request, timeout: int = 60) -> dict:
    """Gửi request, gặp lỗi tạm thời (429/500/503) thì chờ rồi thử lại, tối đa 3 lần.

    Lỗi khác (sai key 400/403, sai model 404...) có thử lại cũng vô ích nên báo lỗi ngay.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            body = read_error_body(error)
            if error.code == 429 and "PerDay" in body:  # hết lượt free trong ngày: thử lại cũng vô ích
                raise RuntimeError("Gemini: đã hết lượt gọi miễn phí trong ngày của model này (mã 429)")
            # Gemini thường ghi sẵn thời gian nên chờ, vd "retryDelay": "37s"; không có thì chờ 2s, rồi 4s.
            found = re.search(r'"retryDelay":\s*"(\d+)', body)
            wait = int(found.group(1)) + 1 if found else 2 * attempt
            if error.code in RETRY_CODES and attempt < MAX_ATTEMPTS and wait <= MAX_WAIT_SECONDS:
                time.sleep(wait)
                continue
            reason = ERROR_MESSAGES.get(error.code, "lỗi không xác định")
            raise RuntimeError(f"Gemini: {reason} (mã {error.code}, {attempt} lần thử)")
        except urllib.error.URLError as error:  # mất mạng, sai địa chỉ...
            raise RuntimeError(f"Gemini: không kết nối được ({error.reason})")
        except TimeoutError:  # quá thời gian chờ
            raise RuntimeError("Gemini: quá thời gian chờ")
        except json.JSONDecodeError:
            raise RuntimeError("Gemini: trả về dữ liệu không phải JSON")


def read_error_body(error: urllib.error.HTTPError) -> str:
    """Nội dung lỗi Gemini gửi kèm (JSON giải thích vì sao lỗi, chờ bao lâu). Không đọc được thì trả rỗng."""
    try:
        return error.read().decode("utf-8", errors="replace")
    except Exception:
        return ""
