"""Sinh câu trả lời từ câu hỏi + các citation đã tìm được.

Chọn provider bằng biến môi trường LLM_PROVIDER:
  - mock   (mặc định): không gọi AI, ghép lại các đoạn trích -> chạy offline, dùng để test/demo.
  - gemini           : gọi Gemini REST API, cần GEMINI_API_KEY.
Nếu chọn gemini mà cấu hình sai thì báo lỗi, KHÔNG âm thầm quay về mock.
"""

import json
import os
import urllib.error
import urllib.request

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
NO_EVIDENCE = "Không tìm thấy đoạn nào liên quan trong các nguồn đang bật."


def generate_answer(question: str, citations: list[dict]) -> str:
    """Hàm duy nhất bên ngoài cần gọi. Lỗi cấu hình/gọi API -> RuntimeError."""
    if not citations:
        return NO_EVIDENCE

    provider = os.environ.get("LLM_PROVIDER", "mock").strip().lower()
    if provider == "mock":
        return mock_answer(citations)
    if provider == "gemini":
        return gemini_answer(question, citations)
    raise RuntimeError(f"LLM_PROVIDER không hợp lệ: {provider}")


def mock_answer(citations: list[dict]) -> str:
    """Trả lời giả: ghép 2 đoạn trích tốt nhất."""
    return "Theo tài liệu: " + " ... ".join(c["quote"] for c in citations[:2])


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
        raise RuntimeError("Thiếu GEMINI_API_KEY khi LLM_PROVIDER=gemini")
    model = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-3.6-flash"

    body = {"contents": [{"parts": [{"text": build_prompt(question, citations)}]}]}
    request = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=json.dumps(body).encode("utf-8"),
        # Gửi key qua header thay vì query string để key không lộ trong URL/log.
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read())
    except urllib.error.URLError as error:  # HTTPError là lớp con của URLError
        raise RuntimeError(f"Gọi Gemini thất bại: {getattr(error, 'code', error.reason)}")

    try:
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(part.get("text", "") for part in parts).strip()
    except (KeyError, IndexError):
        raise RuntimeError("Gemini trả về dữ liệu không hợp lệ")
