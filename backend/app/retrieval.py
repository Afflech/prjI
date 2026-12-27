"""Retrieval: tìm các chunk liên quan nhất tới câu hỏi.

Embedding dùng "hash embedding" (feature hashing) chạy offline, không cần model/API:
  - tách câu thành các từ (token)
  - mỗi từ được băm (hash) vào một ô trong vector DIMENSIONS chiều, ô đó +1
  - chuẩn hóa vector về độ dài 1
Hai đoạn càng nhiều từ chung thì vector càng giống nhau -> cosine càng cao.
"""

import json
import math
import re
import sqlite3
import unicodedata
import zlib

DIMENSIONS = 256
TOP_K = 3  # số chunk tối đa trả về làm citation


def tokenize(text: str) -> list[str]:
    """Tách từ, hỗ trợ tiếng Việt có dấu.

    - NFC: gộp chữ có dấu về một dạng chuẩn ("ệ" có thể được gõ bằng 1 hoặc 2 ký tự).
    - casefold: đưa về chữ thường.
    - [^\\W_]+ : lấy chuỗi chữ/số Unicode liên tiếp, bỏ dấu câu.
    """
    text = unicodedata.normalize("NFC", text).casefold()
    return re.findall(r"[^\W_]+", text)


def embed(text: str) -> list[float]:
    """Biến text thành vector DIMENSIONS chiều đã chuẩn hóa (độ dài = 1)."""
    vector = [0.0] * DIMENSIONS
    for token in tokenize(text):
        # Dùng crc32 chứ không dùng hash() của Python, vì hash() đổi giá trị mỗi lần chạy
        # chương trình -> vector lưu trong DB sẽ không khớp nữa.
        vector[zlib.crc32(token.encode("utf-8")) % DIMENSIONS] += 1
    length = math.sqrt(sum(x * x for x in vector))
    return [x / length for x in vector] if length else vector


def cosine(a: list[float], b: list[float]) -> float:
    """Độ giống nhau của 2 vector. Vì cả hai đã có độ dài 1 nên cosine = tích vô hướng."""
    return sum(x * y for x, y in zip(a, b))


def search(db: sqlite3.Connection, notebook_id: int, question: str) -> list[dict]:
    """Trả về tối đa TOP_K citation tốt nhất trong các source ĐANG BẬT của notebook."""
    question_vector = embed(question)
    question_words = {w for w in tokenize(question) if len(w) >= 2}

    rows = db.execute(
        """
        SELECT chunks.id, chunks.source_id, chunks.page, chunks.text, chunks.embedding,
               sources.title AS source_title
        FROM chunks JOIN sources ON sources.id = chunks.source_id
        WHERE sources.notebook_id = ? AND sources.enabled = 1
        """,
        (notebook_id,),
    ).fetchall()

    results = []
    for row in rows:
        # Lọc trước: chunk phải có ít nhất 1 từ chung với câu hỏi.
        # Lý do: hai từ khác nhau có thể bị băm trùng ô (va chạm hash), khiến cosine > 0
        # dù không liên quan gì.
        if not question_words & set(tokenize(row["text"])):
            continue
        score = cosine(question_vector, json.loads(row["embedding"]))
        results.append(
            {
                "chunk_id": row["id"],
                "source_id": row["source_id"],
                "source_title": row["source_title"],
                "page": row["page"],
                "quote": row["text"],  # trọn chunk (tối đa 90 từ) để LLM thấy đủ ngữ cảnh
                "score": round(score, 4),
            }
        )

    results.sort(key=lambda c: c["score"], reverse=True)
    return results[:TOP_K]
