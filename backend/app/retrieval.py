"""Retrieval: tìm các chunk liên quan nhất tới câu hỏi bằng thuật toán BM25.

BM25 cho điểm một chunk dựa trên các từ khóa của câu hỏi có trong chunk đó:
  - từ HIẾM (chỉ vài chunk có, vd "psk", "dijkstra") được cộng nhiều điểm  -> phần IDF
  - từ xuất hiện nhiều lần trong chunk thì điểm tăng, nhưng tăng chậm dần  -> phần TF bão hòa (K1)
  - chunk dài không được lợi chỉ vì dài                                   -> chuẩn hóa độ dài (B)
Từ quá phổ biến ("the", "là", "của"...) bị bỏ hẳn (STOPWORDS).
"""

import math
import re
import sqlite3
import unicodedata
from collections import Counter

TOP_K = 3     # số chunk tối đa trả về làm citation
K1 = 1.5      # mức "bão hòa": từ lặp lại nhiều lần thì điểm tăng chậm dần
B = 0.75      # mức phạt chunk dài (0 = không phạt, 1 = phạt tối đa)
FULL_CONTEXT_CHARS = 120_000  # ~30 nghìn token: nhỏ hơn thì gửi nguyên cho Gemini (free giới hạn token/phút)

STOPWORDS = set(
    # tiếng Anh
    "a an the is are was were be been of to in on at for with by from and or not this that these those "
    "it its as can will which what how when why who does do did has have had there their than then so "
    "if but into about also only such"
    # tiếng Việt có dấu
    " là của và các có được cho trong với một những này đó thì mà khi để như gì nào thế ra vào không "
    "cũng đã sẽ bị từ theo về hay hoặc rất cái ở lại làm sao"
    # tiếng Việt gõ không dấu
    " la cua va cac co duoc voi mot nhung nay thi ma de nhu gi nao khong cung da se bi tu ve hoac rat cai lai lam"
    .split()
)


def tokenize(text: str) -> list[str]:
    """Tách từ, hỗ trợ tiếng Việt có dấu.

    - NFC: gộp chữ có dấu về một dạng chuẩn ("ệ" có thể được gõ bằng 1 hoặc 2 ký tự).
    - casefold: đưa về chữ thường.
    - [^\\W_]+ : lấy chuỗi chữ/số Unicode liên tiếp, bỏ dấu câu.
    """
    text = unicodedata.normalize("NFC", text).casefold()
    return re.findall(r"[^\W_]+", text)


def keywords(text: str) -> list[str]:
    """Từ khóa = các từ dài từ 2 ký tự trở lên và không phải stopword."""
    return [word for word in tokenize(text) if len(word) >= 2 and word not in STOPWORDS]


def bm25_scores(query: list[str], docs: list[list[str]]) -> list[float]:
    """Điểm BM25 của từng doc (danh sách từ khóa của một chunk) với câu hỏi."""
    n = len(docs)
    avg_len = sum(len(doc) for doc in docs) / n
    doc_freq = Counter(word for doc in docs for word in set(doc))  # mỗi từ nằm trong bao nhiêu chunk

    scores = []
    for doc in docs:
        counts = Counter(doc)  # mỗi từ xuất hiện bao nhiêu lần trong chunk này
        score = 0.0
        for word in set(query):
            tf = counts[word]
            if tf == 0:
                continue
            idf = math.log((n - doc_freq[word] + 0.5) / (doc_freq[word] + 0.5) + 1)
            score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * len(doc) / avg_len))
        scores.append(score)
    return scores


def enabled_chunks(db: sqlite3.Connection, notebook_id: int) -> list[dict]:
    """Mọi chunk thuộc các source ĐANG BẬT của notebook, theo thứ tự trong tài liệu, dạng citation."""
    rows = db.execute(
        """
        SELECT chunks.id, chunks.source_id, chunks.page, chunks.text, sources.title AS source_title
        FROM chunks JOIN sources ON sources.id = chunks.source_id
        WHERE sources.notebook_id = ? AND sources.enabled = 1
        ORDER BY chunks.id
        """,
        (notebook_id,),
    ).fetchall()
    return [
        {
            "chunk_id": row["id"],
            "source_id": row["source_id"],
            "source_title": row["source_title"],
            "page": row["page"],
            "quote": row["text"],  # trọn chunk (tối đa 90 từ) để LLM thấy đủ ngữ cảnh
            "score": 0.0,
        }
        for row in rows
    ]


def fits_full_context(chunks: list[dict]) -> bool:
    """Tài liệu đủ nhỏ để gửi NGUYÊN cho LLM (như NotebookLM) thay vì chỉ TOP_K đoạn tìm được."""
    return sum(len(c["quote"]) for c in chunks) <= FULL_CONTEXT_CHARS


def search(db: sqlite3.Connection, notebook_id: int, question: str) -> list[dict]:
    """Trả về tối đa TOP_K chunk có điểm BM25 cao nhất trong các source đang bật."""
    query = keywords(question)
    chunks = enabled_chunks(db, notebook_id)
    if not query or not chunks:
        return []
    scores = bm25_scores(query, [keywords(c["quote"]) for c in chunks])
    results = [{**c, "score": round(score, 4)} for c, score in zip(chunks, scores) if score > 0]
    results.sort(key=lambda c: c["score"], reverse=True)  # không có từ khóa chung (điểm 0) đã bị bỏ
    return results[:TOP_K]
