"""FastAPI app: khai báo toàn bộ REST API.

Notebook : POST/GET /api/notebooks, PATCH/DELETE /api/notebooks/{id}
Source   : POST /api/notebooks/{id}/sources          (dán text, JSON)
           POST /api/notebooks/{id}/sources/upload   (upload file, body = bytes của file)
           GET  /api/notebooks/{id}/sources
           PATCH/DELETE /api/sources/{id}            (bật/tắt, xóa)
Chat     : POST /api/notebooks/{id}/chat, GET /api/notebooks/{id}/messages
Evidence : GET  /api/chunks/{id}                     (đoạn gốc của một citation)
"""

import json
import sqlite3
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from app import db as database
from app.ingest import extract_pages, file_type, save_source
from app.llm import generate_answer, provider
from app.retrieval import enabled_chunks, fits_full_context, search

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


# ---------- Dữ liệu client gửi lên (Pydantic tự kiểm tra, sai thì trả 422) ----------

class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # tự cắt khoảng trắng 2 đầu


class NotebookIn(Input):
    title: str = Field(min_length=1, max_length=120)


class SourceIn(Input):
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=200_000)


class SourceUpdate(BaseModel):
    enabled: bool


class ChatIn(Input):
    question: str = Field(min_length=1, max_length=2_000)


# ---------- App và các hàm dùng chung ----------

@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()  # chạy 1 lần lúc server khởi động
    yield


app = FastAPI(title="Mini NotebookLM API", lifespan=lifespan)


def get_db():
    """Dependency: mỗi request mở 1 kết nối DB, xong request thì đóng."""
    db = database.connect()
    try:
        yield db
    finally:
        db.close()


def get_or_404(db: sqlite3.Connection, table: str, item_id: int) -> dict:
    """Lấy 1 dòng theo id, không có thì trả lỗi 404. `table` chỉ là hằng số trong code, không lấy từ user."""
    row = db.execute(f"SELECT * FROM {table} WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"Không tìm thấy {table} {item_id}")
    return database.to_dict(row)


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------- Notebook ----------

@app.post("/api/notebooks", status_code=201)
def create_notebook(body: NotebookIn, db=Depends(get_db)):
    with db:
        cursor = db.execute("INSERT INTO notebooks (title) VALUES (?)", (body.title,))
    return get_or_404(db, "notebooks", cursor.lastrowid)


@app.get("/api/notebooks")
def list_notebooks(db=Depends(get_db)):
    rows = db.execute("SELECT * FROM notebooks ORDER BY id DESC").fetchall()
    return [database.to_dict(row) for row in rows]


@app.patch("/api/notebooks/{notebook_id}")
def rename_notebook(notebook_id: int, body: NotebookIn, db=Depends(get_db)):
    get_or_404(db, "notebooks", notebook_id)
    with db:
        db.execute("UPDATE notebooks SET title = ? WHERE id = ?", (body.title, notebook_id))
    return get_or_404(db, "notebooks", notebook_id)


@app.delete("/api/notebooks/{notebook_id}", status_code=204)
def delete_notebook(notebook_id: int, db=Depends(get_db)):
    get_or_404(db, "notebooks", notebook_id)
    with db:  # sources, chunks, messages bị xóa theo nhờ ON DELETE CASCADE
        db.execute("DELETE FROM notebooks WHERE id = ?", (notebook_id,))


# ---------- Source ----------

@app.post("/api/notebooks/{notebook_id}/sources", status_code=201)
def add_pasted_source(notebook_id: int, body: SourceIn, db=Depends(get_db)):
    get_or_404(db, "notebooks", notebook_id)
    source_id = save_source(db, notebook_id, body.title, "text", [(None, body.content)])
    return get_or_404(db, "sources", source_id)


@app.post("/api/notebooks/{notebook_id}/sources/upload", status_code=201)
async def upload_source(notebook_id: int, filename: str, request: Request, db=Depends(get_db)):
    """Body request chính là nội dung file (raw bytes), tên file truyền qua ?filename=..."""
    get_or_404(db, "notebooks", notebook_id)
    kind = file_type(filename)
    data = await request.body()
    if not data:
        raise HTTPException(400, "File rỗng")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File quá 10 MB")
    try:
        # Chạy trong thread riêng: đọc PDF bằng Gemini mất 1-2 phút, chạy thẳng trong hàm async
        # sẽ chặn event loop -> cả server không trả lời request nào khác trong lúc đó.
        pages = await run_in_threadpool(extract_pages, kind, data)
    except RuntimeError as error:
        raise HTTPException(502, str(error))
    source_id = save_source(db, notebook_id, filename, kind, pages)
    return get_or_404(db, "sources", source_id)


@app.get("/api/notebooks/{notebook_id}/sources")
def list_sources(notebook_id: int, db=Depends(get_db)):
    get_or_404(db, "notebooks", notebook_id)
    rows = db.execute(
        "SELECT * FROM sources WHERE notebook_id = ? ORDER BY id DESC", (notebook_id,)
    ).fetchall()
    return [database.to_dict(row) for row in rows]


@app.patch("/api/sources/{source_id}")
def toggle_source(source_id: int, body: SourceUpdate, db=Depends(get_db)):
    get_or_404(db, "sources", source_id)
    with db:
        db.execute("UPDATE sources SET enabled = ? WHERE id = ?", (int(body.enabled), source_id))
    return get_or_404(db, "sources", source_id)


@app.delete("/api/sources/{source_id}", status_code=204)
def delete_source(source_id: int, db=Depends(get_db)):
    get_or_404(db, "sources", source_id)
    with db:  # chunks bị xóa theo nhờ ON DELETE CASCADE
        db.execute("DELETE FROM sources WHERE id = ?", (source_id,))


# ---------- Chat ----------

@app.post("/api/notebooks/{notebook_id}/chat")
def chat(notebook_id: int, body: ChatIn, db=Depends(get_db)):
    """1) chọn đoạn tài liệu  2) LLM sinh câu trả lời  3) lưu cả câu hỏi và câu trả lời.

    Gemini + tài liệu nhỏ: gửi NGUYÊN tài liệu (hỏi "bài này nói gì" cũng trả lời được).
    Còn lại (mock, hoặc tài liệu quá lớn): RAG, chỉ gửi TOP_K đoạn tìm bằng BM25.
    """
    get_or_404(db, "notebooks", notebook_id)
    chunks = enabled_chunks(db, notebook_id)
    if provider() == "gemini" and fits_full_context(chunks):
        candidates = chunks
    else:
        candidates = search(db, notebook_id, body.question)
    try:
        answer, citations = generate_answer(body.question, candidates)
    except RuntimeError as error:
        raise HTTPException(502, str(error))  # 502 = lỗi từ dịch vụ bên ngoài (LLM)

    with db:  # lưu 2 tin nhắn cùng lúc: hoặc cả hai, hoặc không cái nào
        db.execute(
            "INSERT INTO messages (notebook_id, role, content) VALUES (?, 'user', ?)",
            (notebook_id, body.question),
        )
        db.execute(
            "INSERT INTO messages (notebook_id, role, content, citations) VALUES (?, 'assistant', ?, ?)",
            (notebook_id, answer, json.dumps(citations, ensure_ascii=False)),
        )
    return {"answer": answer, "citations": citations}


@app.get("/api/notebooks/{notebook_id}/messages")
def list_messages(notebook_id: int, db=Depends(get_db)):
    get_or_404(db, "notebooks", notebook_id)
    rows = db.execute(
        "SELECT * FROM messages WHERE notebook_id = ? ORDER BY id", (notebook_id,)
    ).fetchall()
    return [database.to_dict(row) for row in rows]


# ---------- Evidence ----------

@app.get("/api/chunks/{chunk_id}")
def get_chunk(chunk_id: int, db=Depends(get_db)):
    row = db.execute(
        """
        SELECT chunks.id, chunks.source_id, chunks.page, chunks.text, sources.title AS source_title
        FROM chunks JOIN sources ON sources.id = chunks.source_id
        WHERE chunks.id = ?
        """,
        (chunk_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"Không tìm thấy chunk {chunk_id}")
    return dict(row)
