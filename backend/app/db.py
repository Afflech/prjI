"""Kết nối SQLite và tạo bảng.

Có 4 bảng:
  notebooks  1 ── n  sources  1 ── n  chunks
  notebooks  1 ── n  messages
Xóa notebook thì sources, chunks, messages của nó tự xóa theo (ON DELETE CASCADE).
"""

import json
import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "app.db"
SCHEMA_VERSION = 2  # tăng lên mỗi khi đổi cấu trúc bảng (v2: bỏ cột chunks.embedding khi chuyển sang BM25)

SCHEMA = """
CREATE TABLE IF NOT EXISTS notebooks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sources (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    notebook_id INTEGER NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    type        TEXT NOT NULL,              -- text | markdown | pdf | pptx
    enabled     INTEGER NOT NULL DEFAULT 1, -- 1 = được dùng khi chat
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chunks (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    page      INTEGER,                      -- số trang PDF / số slide PPTX, NULL nếu không có
    text      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    notebook_id INTEGER NOT NULL REFERENCES notebooks(id) ON DELETE CASCADE,
    role        TEXT NOT NULL,              -- user | assistant
    content     TEXT NOT NULL,
    citations   TEXT NOT NULL DEFAULT '[]', -- danh sách citation dạng JSON
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def connect() -> sqlite3.Connection:
    """Mở kết nối tới file SQLite (đường dẫn đổi được qua biến môi trường NOTEBOOKLM_DB_PATH)."""
    path = Path(os.environ.get("NOTEBOOKLM_DB_PATH", DEFAULT_DB_PATH))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row  # truy cập cột theo tên: row["title"]
    db.execute("PRAGMA foreign_keys = ON")  # SQLite mặc định TẮT khóa ngoại, phải bật để CASCADE chạy
    return db


def init_db() -> None:
    """Tạo bảng nếu chưa có, nâng cấp DB cũ nếu cần. Gọi một lần khi server khởi động.

    PRAGMA user_version là một số nguyên SQLite lưu sẵn trong file DB, dùng để ghi phiên bản schema.
    """
    db = connect()
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version < 2:
        # v1 -> v2: bỏ cột embedding (BM25 chỉ cần text). Giữ nguyên notebook, nguồn, lịch sử chat.
        columns = [row["name"] for row in db.execute("PRAGMA table_info(chunks)")]
        if "embedding" in columns:
            db.execute("ALTER TABLE chunks DROP COLUMN embedding")
    db.executescript(SCHEMA)
    db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    db.close()


def to_dict(row: sqlite3.Row) -> dict:
    """Đổi một dòng SQLite thành dict để trả JSON, kèm chuyển kiểu cho vài cột đặc biệt."""
    data = dict(row)
    if "enabled" in data:
        data["enabled"] = bool(data["enabled"])
    if "citations" in data:
        data["citations"] = json.loads(data["citations"])
    return data
