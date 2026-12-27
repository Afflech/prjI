"""Ingestion: biến một tài liệu thành các chunk (đoạn ~90 từ), lưu vào DB.

Luồng:  file/text  ->  extract_pages()  ->  chunk_text()  ->  bảng chunks
Khi LLM_PROVIDER=gemini, PDF được Gemini đọc (cả hình, công thức) thay vì chỉ lấy chữ bằng pypdf.
"""

import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException

from app import llm

CHUNK_SIZE = 90      # số từ trong một chunk
CHUNK_OVERLAP = 20   # số từ lặp lại giữa 2 chunk liền nhau, để không cắt mất ngữ cảnh

PDF_PAGES_PER_CALL = 8   # Gemini đọc mỗi lần 8 trang: gửi cả file 50+ trang một lần thì bị quá thời gian chờ

FILE_TYPES = {".txt": "text", ".md": "markdown", ".markdown": "markdown", ".pdf": "pdf", ".pptx": "pptx"}


def file_type(filename: str) -> str:
    """Đoán loại tài liệu từ đuôi file. Đuôi không hỗ trợ -> lỗi 415."""
    suffix = Path(filename.lower()).suffix
    if suffix not in FILE_TYPES:
        raise HTTPException(415, "Chỉ hỗ trợ file .txt, .md, .pdf, .pptx")
    return FILE_TYPES[suffix]


def extract_pages(kind: str, data: bytes) -> list[tuple[int | None, str]]:
    """Lấy text từ file. Trả về list (số trang, text); TXT/MD không có trang nên page = None.

    Gọi Gemini có thể mất 1-2 phút: main.py chạy hàm này trong thread riêng để server không bị treo.
    Gemini lỗi -> RuntimeError (API trả 502), không âm thầm quay về pypdf.
    """
    if kind in ("text", "markdown"):
        try:
            return [(None, data.decode("utf-8"))]
        except UnicodeDecodeError:
            raise HTTPException(400, "File TXT/MD phải dùng mã hóa UTF-8")

    if kind == "pdf" and llm.provider() == "gemini":
        pages = read_pdf_with_gemini(data)
        if not pages:
            raise HTTPException(400, "Gemini không đọc được nội dung nào trong file PDF")
        return pages

    try:
        if kind == "pdf":
            from pypdf import PdfReader

            pages = [page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages]
        else:  # pptx: mỗi slide coi như một "trang"
            from pptx import Presentation

            pages = [
                "\n".join(shape.text for shape in slide.shapes if hasattr(shape, "text"))
                for slide in Presentation(BytesIO(data)).slides
            ]
    except Exception:
        raise HTTPException(400, f"Không đọc được file {kind.upper()}")

    # enumerate(..., start=1) để đánh số trang từ 1; bỏ trang rỗng
    result = [(number, text) for number, text in enumerate(pages, start=1) if text.strip()]
    if not result:
        raise HTTPException(400, f"File {kind.upper()} không có text (có thể là bản scan/ảnh)")
    return result


def split_pdf(data: bytes, size: int) -> list[tuple[int, bytes]]:
    """Cắt PDF thành các file nhỏ, mỗi file `size` trang. Trả về list (số trang đầu tiên - 1, bytes)."""
    from pypdf import PdfReader, PdfWriter

    try:
        reader = PdfReader(BytesIO(data))
        parts = []
        for start in range(0, len(reader.pages), size):
            writer = PdfWriter()
            for page in reader.pages[start : start + size]:
                writer.add_page(page)
            buffer = BytesIO()
            writer.write(buffer)
            parts.append((start, buffer.getvalue()))
    except Exception:
        raise HTTPException(400, "Không đọc được file PDF")
    return parts


def read_pdf_with_gemini(data: bytes) -> list[tuple[int, str]]:
    """Cắt PDF thành từng phần, nhờ Gemini đọc, rồi ghép lại với số trang thật.

    GEMINI_PDF_PARALLEL = số phần gửi cùng lúc (mặc định 1 = lần lượt). Đặt theo giới hạn lượt/phút
    của model: model 5 lượt/phút để 1, model 15 lượt/phút (Flash Lite) để 3 thì upload nhanh ~3 lần.
    Trong mỗi phần Gemini đánh số trang từ 1, nên số trang thật = số trang trong phần + `start`.
    """
    parts = split_pdf(data, PDF_PAGES_PER_CALL)
    parallel = max(1, int(os.environ.get("GEMINI_PDF_PARALLEL", "1") or 1))
    with ThreadPoolExecutor(max_workers=parallel) as pool:
        results = pool.map(lambda part: llm.gemini_read_pdf(part[1]), parts)  # map giữ đúng thứ tự các phần
        return [(start + page, text) for (start, _), pages in zip(parts, results) for page, text in pages]


def chunk_text(text: str) -> list[str]:
    """Cắt text thành các đoạn CHUNK_SIZE từ, đoạn sau gối lên đoạn trước CHUNK_OVERLAP từ.

    Ví dụ size=90, overlap=20: đoạn 1 = từ 0..89, đoạn 2 = từ 70..159, ...
    """
    words = text.split()
    if not words:
        return []
    step = CHUNK_SIZE - CHUNK_OVERLAP
    starts = range(0, max(len(words) - CHUNK_OVERLAP, 1), step)
    return [" ".join(words[start : start + CHUNK_SIZE]) for start in starts]


def save_source(
    db: sqlite3.Connection,
    notebook_id: int,
    title: str,
    kind: str,
    pages: list[tuple[int | None, str]],
) -> int:
    """Lưu source và toàn bộ chunk của nó trong MỘT transaction.

    `with db:` tự commit nếu mọi thứ thành công, tự rollback nếu có lỗi giữa chừng,
    nên không bao giờ có source "mồ côi" không có chunk.
    """
    with db:
        cursor = db.execute(
            "INSERT INTO sources (notebook_id, title, type) VALUES (?, ?, ?)",
            (notebook_id, title, kind),
        )
        source_id = cursor.lastrowid
        for page, text in pages:
            for chunk in chunk_text(text):
                db.execute(
                    "INSERT INTO chunks (source_id, page, text) VALUES (?, ?, ?)",
                    (source_id, page, chunk),
                )
    return source_id
