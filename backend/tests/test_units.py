"""Test từng hàm nhỏ: chunking, embedding, rollback, Gemini."""

import io
import json
from unittest.mock import patch

import pytest

from app import db as database
from app import ingest, llm
from app.ingest import chunk_text
from app.retrieval import cosine, embed, tokenize


def test_chunk_text_overlap():
    words = [f"w{i}" for i in range(200)]
    chunks = chunk_text(" ".join(words))
    # bước nhảy = 90 - 20 = 70 -> chunk bắt đầu ở từ 0, 70, 140
    assert [c.split()[0] for c in chunks] == ["w0", "w70", "w140"]
    assert len(chunks[0].split()) == 90
    assert chunks[1].split()[:20] == words[70:90]  # 20 từ gối đầu với chunk trước
    assert chunks[-1].split()[-1] == "w199"        # không mất từ cuối


def test_chunk_text_short_and_empty():
    assert chunk_text("chỉ vài từ") == ["chỉ vài từ"]
    assert chunk_text("   ") == []


def test_tokenize_vietnamese():
    assert tokenize("Đồ THỊ, có đỉnh!") == ["đồ", "thị", "có", "đỉnh"]


def test_embedding_similarity():
    a = embed("cây AVL tự cân bằng")
    assert abs(cosine(a, a) - 1) < 1e-9  # vector đã chuẩn hóa
    assert cosine(a, embed("cây AVL")) > cosine(a, embed("nấu phở bò"))
    assert embed("") == [0.0] * len(a)


def test_save_source_rolls_back_on_error(tmp_path, monkeypatch):
    monkeypatch.setenv("NOTEBOOKLM_DB_PATH", str(tmp_path / "rollback.db"))
    database.init_db()
    db = database.connect()
    db.execute("INSERT INTO notebooks (title) VALUES ('x')")
    db.commit()

    def broken_embed(text):
        raise RuntimeError("embedding lỗi")

    monkeypatch.setattr(ingest, "embed", broken_embed)
    with pytest.raises(RuntimeError):
        ingest.save_source(db, 1, "Notes", "text", [(None, "nội dung bất kỳ")])
    # transaction bị rollback -> không còn source nào
    assert db.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 0
    db.close()


def test_gemini_parses_response(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    payload = {"candidates": [{"content": {"parts": [{"text": "AVL dùng phép xoay [1]."}]}}]}

    class FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    citations = [{"source_title": "Trees.md", "page": None, "quote": "AVL rotates."}]
    with patch("urllib.request.urlopen", return_value=FakeResponse(json.dumps(payload).encode())) as fake:
        answer = llm.generate_answer("AVL cân bằng thế nào?", citations)

    assert answer == "AVL dùng phép xoay [1]."
    sent = fake.call_args[0][0]
    assert sent.get_header("X-goog-api-key") == "test-key"
    assert "test-key" not in sent.full_url  # key không nằm trong URL


def test_unknown_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "abc")
    with pytest.raises(RuntimeError, match="không hợp lệ"):
        llm.generate_answer("q", [{"quote": "x"}])


def test_foreign_keys_cascade(tmp_path, monkeypatch):
    monkeypatch.setenv("NOTEBOOKLM_DB_PATH", str(tmp_path / "fk.db"))
    database.init_db()
    db = database.connect()
    db.execute("INSERT INTO notebooks (title) VALUES ('x')")
    ingest.save_source(db, 1, "Notes", "text", [(None, "một hai ba")])
    db.execute("DELETE FROM notebooks WHERE id = 1")
    assert db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] == 0
    db.close()
