"""Test từng hàm nhỏ: chunking, BM25, rollback, schema, Gemini."""

import io
import json
from unittest.mock import patch

import pytest

from app import db as database
from app import ingest, llm
from app.ingest import chunk_text
from app.retrieval import bm25_scores, keywords, tokenize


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


def test_keywords_drop_stopwords():
    # "the", "là", "gi", "cai" là stopword; "a" quá ngắn
    assert keywords("What is the PSK là cai gi a") == ["psk"]


def test_bm25_rare_word_beats_common_word():
    docs = [["graph", "psk"], ["graph", "tree"], ["graph", "heap"]]
    scores = bm25_scores(["graph", "psk"], docs)
    assert scores[0] > scores[1] == scores[2]  # chỉ doc 0 có từ hiếm "psk"
    assert bm25_scores(["graph"], docs)[0] < bm25_scores(["psk"], docs)[0]  # từ có ở mọi doc gần như vô giá trị
    assert bm25_scores(["queue"], docs) == [0, 0, 0]


def test_bm25_repeated_word_saturates():
    one, three, nine = bm25_scores(["psk"], [["psk", "x", "x", "x", "x", "x", "x", "x", "x"],
                                            ["psk"] * 3 + ["x"] * 6, ["psk"] * 9, ["y"] * 9])[:3]
    assert one < three < nine and (nine - three) < (three - one) * 3  # tăng nhưng chậm dần


def test_old_database_is_migrated(tmp_path, monkeypatch):
    """DB v1 (còn cột chunks.embedding) -> tự bỏ cột, giữ nguyên dữ liệu, dùng tiếp được."""
    monkeypatch.setenv("NOTEBOOKLM_DB_PATH", str(tmp_path / "old.db"))
    db = database.connect()
    db.executescript(database.SCHEMA.replace("text      TEXT NOT NULL", "text TEXT NOT NULL, embedding TEXT NOT NULL"))
    db.execute("INSERT INTO notebooks (title) VALUES ('cũ')")
    db.execute("INSERT INTO sources (notebook_id, title, type) VALUES (1, 'n', 'text')")
    db.execute("INSERT INTO chunks (source_id, text, embedding) VALUES (1, 'dijkstra negative weight', '[]')")
    db.commit()
    db.close()

    database.init_db()
    db = database.connect()
    columns = [row["name"] for row in db.execute("PRAGMA table_info(chunks)")]
    assert "embedding" not in columns
    assert db.execute("PRAGMA user_version").fetchone()[0] == database.SCHEMA_VERSION
    ingest.save_source(db, 1, "mới", "text", [(None, "bfs queue")])  # insert theo schema mới chạy được
    from app.retrieval import search
    assert search(db, 1, "dijkstra")[0]["quote"] == "dijkstra negative weight"  # dữ liệu cũ còn nguyên
    db.close()
    database.init_db()  # chạy lại lần nữa không lỗi


def test_save_source_rolls_back_on_error(tmp_path, monkeypatch):
    monkeypatch.setenv("NOTEBOOKLM_DB_PATH", str(tmp_path / "rollback.db"))
    database.init_db()
    db = database.connect()
    db.execute("INSERT INTO notebooks (title) VALUES ('x')")
    db.commit()

    def broken_chunk_text(text):
        raise RuntimeError("chunking lỗi")

    monkeypatch.setattr(ingest, "chunk_text", broken_chunk_text)  # lỗi xảy ra SAU khi đã INSERT source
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
        answer, used = llm.generate_answer("AVL cân bằng thế nào?", citations)

    assert answer == "AVL dùng phép xoay [1]."
    assert used == citations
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


def test_llm_prompt_gets_whole_chunk(tmp_path, monkeypatch):
    """Bug 2026-12-27: quote từng bị cắt 240 ký tự nên câu trả lời ở cuối chunk không tới được LLM."""
    from app.retrieval import search

    monkeypatch.setenv("NOTEBOOKLM_DB_PATH", str(tmp_path / "prompt.db"))
    database.init_db()
    db = database.connect()
    db.execute("INSERT INTO notebooks (title) VALUES ('x')")
    filler = "Dijkstra computes shortest paths from one source vertex. " * 6  # > 240 ký tự
    ingest.save_source(db, 1, "graph", "text", [(None, filler + "It fails with negative weight edges.")])

    citations = search(db, 1, "When does Dijkstra fail?")
    assert "negative weight" in llm.build_prompt("q", citations)
    assert len(llm.mock_answer(citations)) < 250  # câu trả lời mock vẫn ngắn gọn
    db.close()


def fake_http_error(code, body=""):
    import urllib.error

    return urllib.error.HTTPError("https://gemini", code, "error", {}, io.BytesIO(body.encode()))


def gemini_ok_response(text="OK [1]"):
    payload = {"candidates": [{"content": {"parts": [{"text": text}]}}]}

    class FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    return FakeResponse(json.dumps(payload).encode())


CITATIONS = [{"source_title": "Trees.md", "page": None, "quote": "AVL rotates."}]


def test_gemini_retries_on_503_then_succeeds(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    waits = []
    monkeypatch.setattr(llm.time, "sleep", waits.append)  # không chờ thật trong test
    responses = [fake_http_error(503), fake_http_error(429), gemini_ok_response()]

    with patch("urllib.request.urlopen", side_effect=responses) as fake:
        assert llm.generate_answer("q", CITATIONS)[0] == "OK [1]"
    assert fake.call_count == 3
    assert waits == [2, 4]


def test_gemini_gives_up_after_3_attempts(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)

    with patch("urllib.request.urlopen", side_effect=[fake_http_error(503)] * 3) as fake:
        with pytest.raises(RuntimeError, match="quá tải.*mã 503, 3 lần thử"):
            llm.generate_answer("q", CITATIONS)
    assert fake.call_count == 3


def test_gemini_does_not_retry_404(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)

    with patch("urllib.request.urlopen", side_effect=[fake_http_error(404)]) as fake:
        with pytest.raises(RuntimeError, match="sai tên model.*mã 404, 1 lần thử"):
            llm.generate_answer("q", CITATIONS)
    assert fake.call_count == 1  # sai tên model: thử lại cũng vô ích


def test_gemini_timeout_becomes_runtime_error(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    with patch("urllib.request.urlopen", side_effect=TimeoutError()):
        with pytest.raises(RuntimeError, match="quá thời gian chờ"):  # -> API trả 502, không phải 500
            llm.generate_answer("q", CITATIONS)



def use_gemini(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)


def test_500_is_retried(monkeypatch):
    use_gemini(monkeypatch)
    with patch("urllib.request.urlopen", side_effect=[fake_http_error(500), gemini_ok_response()]) as fake:
        assert llm.generate_answer("q", CITATIONS)[0] == "OK [1]"
    assert fake.call_count == 2


def test_429_message_is_friendly(monkeypatch):
    use_gemini(monkeypatch)
    with patch("urllib.request.urlopen", side_effect=[fake_http_error(429)] * 3):
        with pytest.raises(RuntimeError, match="vượt giới hạn lượt gọi"):
            llm.generate_answer("q", CITATIONS)


def test_empty_answer_is_an_error(monkeypatch):
    use_gemini(monkeypatch)
    empty = {"candidates": [{"content": {"parts": [{"text": "   "}]}}]}

    class FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    with patch("urllib.request.urlopen", return_value=FakeResponse(json.dumps(empty).encode())):
        with pytest.raises(RuntimeError, match="rỗng"):
            llm.generate_answer("q", CITATIONS)


def test_non_json_response_is_an_error(monkeypatch):
    use_gemini(monkeypatch)

    class HtmlResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    with patch("urllib.request.urlopen", return_value=HtmlResponse(b"<html>error</html>")):
        with pytest.raises(RuntimeError, match="không phải JSON"):
            llm.generate_answer("q", CITATIONS)


def test_keep_cited_renumbers_and_drops_unused():
    chunks = [{"quote": f"đoạn {i}"} for i in range(1, 6)]
    text, used = llm.keep_cited("Ý A [4]. Ý B [2, 4]. Ý C [9].", chunks)
    assert text == "Ý A [1]. Ý B [2][1]. Ý C ."   # [9] không tồn tại -> bỏ
    assert used == [chunks[3], chunks[1]]
    assert llm.keep_cited("Xin chào!", chunks) == ("Xin chào!", [])


def test_gemini_reads_pdf_pages(monkeypatch):
    use_gemini(monkeypatch)
    pages = json.dumps([{"page": 1, "text": "Tiêu đề"}, {"page": 2, "text": " "}, {"page": 3, "text": "Hình: eye diagram"}])
    with patch("urllib.request.urlopen", return_value=gemini_ok_response(pages)) as fake:
        assert llm.gemini_read_pdf(b"%PDF-fake") == [(1, "Tiêu đề"), (3, "Hình: eye diagram")]  # bỏ trang rỗng
    body = json.loads(fake.call_args[0][0].data)
    assert body["contents"][0]["parts"][0]["inline_data"]["mime_type"] == "application/pdf"
    assert body["generationConfig"]["responseMimeType"] == "application/json"


def test_gemini_pdf_bad_format_is_an_error(monkeypatch):
    use_gemini(monkeypatch)
    with patch("urllib.request.urlopen", return_value=gemini_ok_response('{"khong": "phai list"}')):
        with pytest.raises(RuntimeError, match="đọc PDF"):
            llm.gemini_read_pdf(b"%PDF-fake")


def test_pdf_read_by_gemini_in_parts_keeps_real_page_numbers(monkeypatch):
    """PDF 20 trang -> 3 phần (8 + 8 + 4 trang); trang 1 của phần 2 phải thành trang 9."""
    from io import BytesIO

    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for _ in range(20):
        writer.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    writer.write(buffer)

    def fake_read(part: bytes):
        n = len(PdfReader(BytesIO(part)).pages)
        return [(1, f"đầu phần {n} trang"), (n, "cuối phần")]  # Gemini đánh số trong phần từ 1

    monkeypatch.setattr(llm, "gemini_read_pdf", fake_read)
    pages = ingest.read_pdf_with_gemini(buffer.getvalue())
    assert [page for page, _ in pages] == [1, 8, 9, 16, 17, 20]
    assert [text for page, text in pages if page in (1, 9, 17)] == ["đầu phần 8 trang"] * 2 + ["đầu phần 4 trang"]


def test_429_waits_as_long_as_gemini_asks(monkeypatch):
    use_gemini(monkeypatch)
    waits = []
    monkeypatch.setattr(llm.time, "sleep", waits.append)
    body = '{"error": {"code": 429, "details": [{"retryDelay": "37s"}]}}'
    with patch("urllib.request.urlopen", side_effect=[fake_http_error(429, body), gemini_ok_response()]):
        assert llm.generate_answer("q", CITATIONS)[0] == "OK [1]"
    assert waits == [38]  # chờ đúng thời gian Gemini yêu cầu (+1 giây cho chắc)


def test_429_daily_quota_is_not_retried(monkeypatch):
    use_gemini(monkeypatch)
    body = '{"error": {"details": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}}'
    with patch("urllib.request.urlopen", side_effect=[fake_http_error(429, body)]) as fake:
        with pytest.raises(RuntimeError, match="hết lượt gọi miễn phí trong ngày"):
            llm.generate_answer("q", CITATIONS)
    assert fake.call_count == 1


def test_pdf_parts_read_in_parallel_keep_order(monkeypatch):
    """GEMINI_PDF_PARALLEL=3: 3 phần chạy cùng lúc, kết quả vẫn đúng thứ tự trang."""
    import threading
    import time as real_time
    from io import BytesIO

    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for _ in range(24):  # 3 phần x 8 trang
        writer.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    writer.write(buffer)

    running, peak, lock = [0], [0], threading.Lock()

    def fake_read(part: bytes):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        real_time.sleep(0.05)  # giả lập chờ Gemini, để các phần kịp chạy chồng lên nhau
        with lock:
            running[0] -= 1
        return [(1, "đầu phần")]

    monkeypatch.setattr(llm, "gemini_read_pdf", fake_read)
    monkeypatch.setenv("GEMINI_PDF_PARALLEL", "3")
    pages = ingest.read_pdf_with_gemini(buffer.getvalue())
    assert [page for page, _ in pages] == [1, 9, 17]
    assert peak[0] == 3  # đúng là 3 phần chạy cùng lúc


def test_gemini_answer_drops_markdown_bold(monkeypatch):
    use_gemini(monkeypatch)
    with patch("urllib.request.urlopen", return_value=gemini_ok_response("**Eye diagram** là đồ thị [1]")) as fake:
        assert llm.generate_answer("q", CITATIONS)[0] == "Eye diagram là đồ thị [1]"
    prompt = json.loads(fake.call_args[0][0].data)["contents"][0]["parts"][0]["text"]
    assert "KHÔNG dùng Markdown" in prompt and "không mở đầu bằng lời chào" in prompt
    assert r"$\cos(2\pi f_0 t)$" in prompt  # công thức viết bằng LaTeX để frontend vẽ bằng KaTeX
