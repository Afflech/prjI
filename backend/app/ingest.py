"""Ingestion: biến một tài liệu thành các chunk đã có embedding, lưu vào DB.

Luồng:  file/text  ->  extract_pages()  ->  chunk_text()  ->  embed()  ->  bảng chunks
"""

import json
import sqlite3
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException

from app.retrieval import embed

CHUNK_SIZE = 90      # số từ trong một chunk
CHUNK_OVERLAP = 20   # số từ lặp lại giữa 2 chunk liền nhau, để không cắt mất ngữ cảnh

FILE_TYPES = {".txt": "text", ".md": "markdown", ".markdown": "markdown", ".pdf": "pdf", ".pptx": "pptx"}


def file_type(filename: str) -> str:
    """Đoán loại tài liệu từ đuôi file. Đuôi không hỗ trợ -> lỗi 415."""
    suffix = Path(filename.lower()).suffix
    if suffix not in FILE_TYPES:
        raise HTTPException(415, "Chỉ hỗ trợ file .txt, .md, .pdf, .pptx")
    return FILE_TYPES[suffix]


def extract_pages(kind: str, data: bytes) -> list[tuple[int | None, str]]:
    """Lấy text từ file. Trả về list (số trang, text); TXT/MD không có trang nên page = None."""
    if kind in ("text", "markdown"):
        try:
            return [(None, data.decode("utf-8"))]
        except UnicodeDecodeError:
            raise HTTPException(400, "File TXT/MD phải dùng mã hóa UTF-8")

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
                    "INSERT INTO chunks (source_id, page, text, embedding) VALUES (?, ?, ?, ?)",
                    (source_id, page, chunk, json.dumps(embed(chunk))),
                )
    return source_id
