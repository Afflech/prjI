"""Test toàn bộ luồng qua HTTP API: notebook -> source -> chat -> citation -> evidence."""

import json
from io import BytesIO
from unittest.mock import patch


def add_text(client, notebook_id, title, content):
    return client.post(f"/api/notebooks/{notebook_id}/sources", json={"title": title, "content": content})


def upload(client, notebook_id, filename, data):
    return client.post(f"/api/notebooks/{notebook_id}/sources/upload", params={"filename": filename}, content=data)


def ask(client, notebook_id, question):
    response = client.post(f"/api/notebooks/{notebook_id}/chat", json={"question": question})
    assert response.status_code == 200
    return response.json()


def test_notebook_crud(client):
    created = client.post("/api/notebooks", json={"title": "  Algorithms  "})
    assert created.status_code == 201
    notebook = created.json()
    assert notebook["title"] == "Algorithms"  # khoảng trắng 2 đầu bị cắt

    assert client.post("/api/notebooks", json={"title": "   "}).status_code == 422
    assert [n["id"] for n in client.get("/api/notebooks").json()] == [notebook["id"]]

    renamed = client.patch(f"/api/notebooks/{notebook['id']}", json={"title": "Algorithms 101"})
    assert renamed.json()["title"] == "Algorithms 101"

    assert client.delete(f"/api/notebooks/{notebook['id']}").status_code == 204
    assert client.get(f"/api/notebooks/{notebook['id']}/messages").status_code == 404


def test_chat_returns_citation_and_evidence(client, notebook):
    source = add_text(client, notebook["id"], "Trees.md", "AVL trees rotate after insertions to keep the tree balanced.").json()
    assert source["enabled"] is True

    chat = ask(client, notebook["id"], "How do AVL trees stay balanced?")
    citation = chat["citations"][0]
    assert citation["source_id"] == source["id"]
    assert citation["source_title"] == "Trees.md"
    assert "AVL trees rotate" in citation["quote"]

    evidence = client.get(f"/api/chunks/{citation['chunk_id']}").json()
    assert evidence["source_id"] == source["id"]
    assert "balanced" in evidence["text"]

    history = client.get(f"/api/notebooks/{notebook['id']}/messages").json()
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[1]["citations"][0]["chunk_id"] == citation["chunk_id"]


def test_disabled_source_is_not_cited(client, notebook):
    source = add_text(client, notebook["id"], "Trees", "AVL trees rotate to stay balanced.").json()
    client.patch(f"/api/sources/{source['id']}", json={"enabled": False})

    chat = ask(client, notebook["id"], "How do AVL trees stay balanced?")
    assert chat["citations"] == []
    assert "Không tìm thấy" in chat["answer"]


def test_unrelated_question_has_no_citation(client, notebook):
    add_text(client, notebook["id"], "Museum", "We study art in an old museum.")
    assert ask(client, notebook["id"], "AI")["citations"] == []


def test_delete_source(client, notebook):
    source = add_text(client, notebook["id"], "Notes", "Binary search halves the range.").json()
    assert client.delete(f"/api/sources/{source['id']}").status_code == 204
    assert client.get(f"/api/notebooks/{notebook['id']}/sources").json() == []


def test_upload_markdown_vietnamese(client, notebook):
    data = "# Đồ thị\n\nĐồ thị có đỉnh và cạnh. Thuật toán BFS duyệt các đỉnh theo lớp.".encode()
    source = upload(client, notebook["id"], "do-thi.md", data)
    assert source.status_code == 201
    assert source.json()["type"] == "markdown"

    citation = ask(client, notebook["id"], "BFS duyệt đồ thị như thế nào?")["citations"][0]
    assert "Đồ thị" in citation["quote"]
    assert citation["page"] is None


def test_upload_pdf_keeps_page_number(client, notebook):
    pdf = make_pdf("Smoke PDF mentions eigenvalues.")
    assert upload(client, notebook["id"], "lecture.pdf", pdf).status_code == 201
    citation = ask(client, notebook["id"], "What about eigenvalues?")["citations"][0]
    assert citation["page"] == 1


def test_upload_pptx_uses_slide_number(client, notebook):
    from pptx import Presentation

    deck = Presentation()
    deck.slides.add_slide(deck.slide_layouts[6])  # slide 1 trống
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.shapes.add_textbox(0, 0, 5_000_000, 500_000).text = "Dijkstra finds shortest paths."
    buffer = BytesIO()
    deck.save(buffer)

    assert upload(client, notebook["id"], "slides.pptx", buffer.getvalue()).status_code == 201
    citation = ask(client, notebook["id"], "What does Dijkstra find?")["citations"][0]
    assert citation["page"] == 2


def test_rejected_uploads(client, notebook):
    assert upload(client, notebook["id"], "old.ppt", b"x").status_code == 415
    assert upload(client, notebook["id"], "notes.docx", b"x").status_code == 415
    assert upload(client, notebook["id"], "empty.txt", b"").status_code == 400
    assert upload(client, notebook["id"], "latin1.txt", "café".encode("latin-1")).status_code == 400
    assert upload(client, notebook["id"], "big.txt", b"x" * (10 * 1024 * 1024 + 1)).status_code == 413
    assert upload(client, notebook["id"], "broken.pdf", b"not a pdf").status_code == 400


def test_gemini_without_key_returns_502(client, notebook, monkeypatch):
    add_text(client, notebook["id"], "Trees", "AVL trees rotate to stay balanced.")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = client.post(f"/api/notebooks/{notebook['id']}/chat", json={"question": "AVL trees?"})
    assert response.status_code == 502
    assert "GEMINI_API_KEY" in response.json()["detail"]
    # lỗi thì không lưu tin nhắn nào
    assert client.get(f"/api/notebooks/{notebook['id']}/messages").json() == []


def make_pdf(text: str) -> bytes:
    """Tạo một file PDF 1 trang có chữ, để test mà không cần file mẫu."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 18 Tf 72 720 Td ({text}) Tj ET".encode())
    page[NameObject("/Contents")] = writer._add_object(stream)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class FakeGemini:
    """Giả lập Gemini: trả lời lần lượt các text cho trước, ghi lại prompt đã nhận."""

    def __init__(self, *texts):
        self.texts, self.prompts = list(texts), []

    def __call__(self, request, timeout):
        self.prompts.append(json.loads(request.data)["contents"][0]["parts"][-1]["text"])
        payload = {"candidates": [{"content": {"parts": [{"text": self.texts.pop(0)}]}}]}
        return FakeResponse(json.dumps(payload).encode())


class FakeResponse(BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def use_gemini(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")


def test_gemini_gets_whole_document_and_cites_only_used(client, notebook, monkeypatch):
    """Tài liệu nhỏ: gửi mọi đoạn (kể cả không chung từ khóa), chỉ hiện citation được nhắc tới."""
    add_text(client, notebook["id"], "Trees", "AVL trees rotate to stay balanced.")
    add_text(client, notebook["id"], "Sorting", "Merge sort splits the array in half.")
    use_gemini(monkeypatch)
    gemini = FakeGemini("Bài học nói về cây AVL và sắp xếp trộn [2].")
    with patch("urllib.request.urlopen", side_effect=gemini):
        result = ask(client, notebook["id"], "bài này nói gì?")  # không có từ khóa nào khớp tài liệu

    assert "AVL trees rotate" in gemini.prompts[0] and "Merge sort" in gemini.prompts[0]
    assert result["answer"] == "Bài học nói về cây AVL và sắp xếp trộn [1]."  # [2] được đánh số lại
    assert [c["source_title"] for c in result["citations"]] == ["Sorting"]


def test_gemini_reads_uploaded_pdf(client, notebook, monkeypatch):
    use_gemini(monkeypatch)
    pages = json.dumps([{"page": 1, "text": "Bài 9: PAM"}, {"page": 41, "text": "Hình eye diagram của 4-PAM"}])
    with patch("urllib.request.urlopen", side_effect=FakeGemini(pages, "Eye diagram ở trang 41 [2].")):
        response = upload(client, notebook["id"], "Lec09.pdf", make_pdf("chi co tieu de"))
        assert response.status_code == 201
        result = ask(client, notebook["id"], "eye diagram là gì?")

    assert result["citations"][0]["page"] == 41
    assert "eye diagram của 4-PAM" in result["citations"][0]["quote"]


def test_gemini_pdf_error_returns_502_and_saves_nothing(client, notebook, monkeypatch):
    use_gemini(monkeypatch)
    with patch("urllib.request.urlopen", side_effect=FakeGemini("khong phai json")):
        response = upload(client, notebook["id"], "Lec09.pdf", make_pdf("x"))
    assert response.status_code == 502
    assert client.get(f"/api/notebooks/{notebook['id']}/sources").json() == []
