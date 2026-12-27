"""Sinh câu trả lời từ câu hỏi + các citation đã tìm được.

Chọn provider bằng biến môi trường LLM_PROVIDER:
  - mock   (mặc định): không gọi AI, ghép lại các đoạn trích -> chạy offline, dùng để test/demo.
  - gemini           : gọi Gemini REST API, cần GEMINI_API_KEY.
Nếu chọn gemini mà cấu hình sai hoặc gọi lỗi thì báo lỗi, KHÔNG âm thầm quay về mock.
"""

import json
import os
import time
import urllib.error
import urllib.request

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
NO_EVIDENCE = "Không tìm thấy đoạn nào liên quan trong các nguồn đang bật."

RETRY_CODES = (429, 500, 503)  # lỗi tạm thời: gửi quá nhanh / server lỗi / server quá tải -> thử lại được
MAX_ATTEMPTS = 3
ERROR_MESSAGES = {  # đổi mã HTTP sang câu dễ hiểu để hiện lên giao diện
    400: "yêu cầu không hợp lệ hoặc API key sai",
    403: "API key không có quyền",
    404: "sai tên model",
    429: "vượt giới hạn lượt gọi, thử lại sau",
    500: "server lỗi tạm thời, thử lại sau ít phút",
    503: "server đang quá tải, thử lại sau ít phút",
}


def generate_answer(question: str, citations: list[dict]) -> str:
    """Hàm duy nhất bên ngoài cần gọi. Lỗi cấu hình/gọi API -> RuntimeError (API trả 502)."""
    if not citations:
        return NO_EVIDENCE  # không có tài liệu liên quan thì khỏi gọi AI, đỡ tốn lượt free

    provider = os.environ.get("LLM_PROVIDER", "mock").strip().lower()
    if provider == "mock":
        return mock_answer(citations)
    if provider == "gemini":
        return gemini_answer(question, citations)
    raise RuntimeError(f"LLM_PROVIDER không hợp lệ: {provider}")


def mock_answer(citations: list[dict]) -> str:
    """Trả lời giả: ghép phần đầu của 2 đoạn trích tốt nhất (cắt 200 ký tự cho dễ đọc)."""
    return "Theo tài liệu: " + " ... ".join(c["quote"][:200] for c in citations[:2])


def build_prompt(question: str, citations: list[dict]) -> str:
    """Prompt yêu cầu model CHỈ trả lời dựa trên các đoạn trích, và đánh dấu nguồn [1], [2]..."""
    sources = "\n".join(
        f"[{i}] {c['source_title']}" + (f" (trang {c['page']})" if c["page"] else "") + f": {c['quote']}"
        for i, c in enumerate(citations, start=1)
    )
    return (
        "Bạn là trợ lý học tập. Chỉ trả lời dựa trên các đoạn trích dưới đây. "
        "Nếu các đoạn trích không chứa câu trả lời, hãy nói rõ là không tìm thấy. "
        "Ghi nguồn bằng số trong ngoặc vuông như [1].\n\n"
        f"Nguồn:\n{sources}\n\nCâu hỏi: {question}"
    )


def gemini_answer(question: str, citations: list[dict]) -> str:
    """Gọi Gemini generateContent bằng thư viện chuẩn urllib (không cần SDK)."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Gemini: thiếu GEMINI_API_KEY")
    model = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-3.6-flash"

    body = {"contents": [{"parts": [{"text": build_prompt(question, citations)}]}]}
    request = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=json.dumps(body).encode("utf-8"),
        # Gửi key qua header thay vì query string để key không lộ trong URL/log.
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    data = send_with_retry(request)

    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(part.get("text", "") for part in parts).strip()
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("Gemini: trả về dữ liệu không đúng định dạng")
    if not text:  # bị chặn giữa chừng -> không lưu tin nhắn trống vào lịch sử
        raise RuntimeError("Gemini: trả về câu trả lời rỗng")
    return text


def send_with_retry(request: urllib.request.Request) -> dict:
    """Gửi request, gặp lỗi tạm thời (429/500/503) thì chờ rồi thử lại, tối đa 3 lần.

    Lỗi khác (sai key 400/403, sai model 404...) có thử lại cũng vô ích nên báo lỗi ngay.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:  # model mới có lúc mất ~25s
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            if error.code in RETRY_CODES and attempt < MAX_ATTEMPTS:
                time.sleep(2 * attempt)  # chờ 2 giây, rồi 4 giây: lần sau chờ lâu hơn để server kịp hồi
                continue
            reason = ERROR_MESSAGES.get(error.code, "lỗi không xác định")
            raise RuntimeError(f"Gemini: {reason} (mã {error.code}, {attempt} lần thử)")
        except urllib.error.URLError as error:  # mất mạng, sai địa chỉ...
            raise RuntimeError(f"Gemini: không kết nối được ({error.reason})")
        except TimeoutError:  # quá 60s không trả lời
            raise RuntimeError("Gemini: quá thời gian chờ")
        except json.JSONDecodeError:
            raise RuntimeError("Gemini: trả về dữ liệu không phải JSON")
