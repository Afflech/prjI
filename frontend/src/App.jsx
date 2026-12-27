import { useEffect, useState } from "react";
import { api } from "./api.js";

// Giao diện 3 cột:  [Notebook + Nguồn]  [Chat]  [Bằng chứng]
export default function App() {
  // ----- State -----
  const [notebooks, setNotebooks] = useState([]);
  const [notebookId, setNotebookId] = useState(null); // notebook đang chọn
  const [sources, setSources] = useState([]);
  const [messages, setMessages] = useState([]);
  const [evidence, setEvidence] = useState(null);     // chunk đang xem ở cột phải
  const [newTitle, setNewTitle] = useState("");
  const [paste, setPaste] = useState({ title: "", content: "" });
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);            // đang chờ server -> khóa nút
  const [error, setError] = useState("");

  const notebook = notebooks.find((n) => n.id === notebookId);

  // Mở trang -> tải danh sách notebook
  useEffect(() => {
    run(loadNotebooks);
  }, []);

  // Đổi notebook -> tải nguồn và lịch sử chat của notebook đó
  useEffect(() => {
    setEvidence(null);
    if (notebookId) run(() => loadNotebook(notebookId));
    else {
      setSources([]);
      setMessages([]);
    }
  }, [notebookId]);

  // Chạy một tác vụ gọi API: bật busy, bắt lỗi để hiện lên màn hình
  async function run(action) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function loadNotebooks(selectId) {
    const list = await api("/api/notebooks");
    setNotebooks(list);
    // chọn notebook vừa tạo, hoặc giữ notebook đang chọn, hoặc chọn cái đầu tiên
    const keep = list.some((n) => n.id === notebookId) ? notebookId : list[0]?.id ?? null;
    setNotebookId(selectId ?? keep);
  }

  async function loadNotebook(id) {
    setSources(await api(`/api/notebooks/${id}/sources`));
    setMessages(await api(`/api/notebooks/${id}/messages`));
  }

  // ----- Notebook -----
  function createNotebook(e) {
    e.preventDefault();
    run(async () => {
      const created = await api("/api/notebooks", { method: "POST", json: { title: newTitle } });
      setNewTitle("");
      await loadNotebooks(created.id);
    });
  }

  function renameNotebook() {
    const title = window.prompt("Tên mới:", notebook.title);
    if (!title) return;
    run(async () => {
      await api(`/api/notebooks/${notebookId}`, { method: "PATCH", json: { title } });
      await loadNotebooks();
    });
  }

  function deleteNotebook() {
    if (!window.confirm(`Xóa notebook "${notebook.title}"?`)) return;
    run(async () => {
      await api(`/api/notebooks/${notebookId}`, { method: "DELETE" });
      setNotebookId(null);
      await loadNotebooks();
    });
  }

  // ----- Nguồn -----
  function addText(e) {
    e.preventDefault();
    run(async () => {
      await api(`/api/notebooks/${notebookId}/sources`, { method: "POST", json: paste });
      setPaste({ title: "", content: "" });
      await loadNotebook(notebookId);
    });
  }

  function uploadFile(e) {
    const file = e.target.files[0];
    e.target.value = ""; // reset để chọn lại cùng file vẫn kích hoạt onChange
    if (!file) return;
    run(async () => {
      const name = encodeURIComponent(file.name);
      // gửi nguyên nội dung file làm body, tên file đi qua query string
      await api(`/api/notebooks/${notebookId}/sources/upload?filename=${name}`, {
        method: "POST",
        body: file,
      });
      await loadNotebook(notebookId);
    });
  }

  function toggleSource(source) {
    run(async () => {
      await api(`/api/sources/${source.id}`, { method: "PATCH", json: { enabled: !source.enabled } });
      await loadNotebook(notebookId);
    });
  }

  function deleteSource(source) {
    if (!window.confirm(`Xóa nguồn "${source.title}"?`)) return;
    run(async () => {
      await api(`/api/sources/${source.id}`, { method: "DELETE" });
      if (evidence?.source_id === source.id) setEvidence(null);
      await loadNotebook(notebookId);
    });
  }

  // ----- Chat -----
  function sendQuestion(e) {
    e.preventDefault();
    run(async () => {
      await api(`/api/notebooks/${notebookId}/chat`, { method: "POST", json: { question } });
      setQuestion("");
      setMessages(await api(`/api/notebooks/${notebookId}/messages`));
    });
  }

  function openCitation(citation) {
    run(async () => setEvidence(await api(`/api/chunks/${citation.chunk_id}`)));
  }

  // ----- Giao diện -----
  return (
    <div className="layout">
      {/* Cột trái: notebook + nguồn */}
      <aside className="panel">
        <h1>Mini NotebookLM</h1>

        <form onSubmit={createNotebook} className="row">
          <input aria-label="Tên notebook mới" placeholder="Notebook mới" value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)} />
          <button disabled={busy || !newTitle.trim()}>Tạo</button>
        </form>

        <ul className="list">
          {notebooks.map((n) => (
            <li key={n.id}>
              <button className={n.id === notebookId ? "selected" : ""} onClick={() => setNotebookId(n.id)}>
                {n.title}
              </button>
            </li>
          ))}
        </ul>

        {notebook && (
          <>
            <div className="row">
              <button onClick={renameNotebook} disabled={busy}>Đổi tên</button>
              <button onClick={deleteNotebook} disabled={busy}>Xóa notebook</button>
            </div>

            <h2>Nguồn</h2>
            <label className="upload">
              Tải tệp lên (.txt .md .pdf .pptx)
              <input type="file" aria-label="Tải tệp nguồn lên" accept=".txt,.md,.markdown,.pdf,.pptx"
                onChange={uploadFile} disabled={busy} />
            </label>

            <form onSubmit={addText} className="stack">
              <input aria-label="Tên nguồn" placeholder="Tên nguồn" value={paste.title}
                onChange={(e) => setPaste({ ...paste, title: e.target.value })} />
              <textarea aria-label="Nội dung nguồn" placeholder="Hoặc dán văn bản vào đây" rows="4"
                value={paste.content} onChange={(e) => setPaste({ ...paste, content: e.target.value })} />
              <button disabled={busy || !paste.title.trim() || !paste.content.trim()}>Thêm nguồn</button>
            </form>

            <ul className="list">
              {sources.map((s) => (
                <li key={s.id} className="source">
                  <label>
                    <input type="checkbox" aria-label={`Bật/tắt nguồn ${s.title}`} checked={s.enabled}
                      onChange={() => toggleSource(s)} disabled={busy} />
                    {s.title} <small>({s.type})</small>
                  </label>
                  <button onClick={() => deleteSource(s)} disabled={busy}>Xóa</button>
                </li>
              ))}
              {sources.length === 0 && <li className="muted">Chưa có nguồn.</li>}
            </ul>
          </>
        )}
      </aside>

      {/* Cột giữa: chat */}
      <main className="panel chat">
        <h2>{notebook ? notebook.title : "Hãy tạo hoặc chọn một notebook"}</h2>
        {error && <p className="error" role="alert">{error}</p>}

        <div className="messages">
          {messages.map((m) => (
            <div key={m.id} className={`message ${m.role}`}>
              <b>{m.role === "user" ? "Bạn" : "Trợ lý"}:</b> {m.content}
              <div>
                {m.citations.map((c, i) => (
                  <button key={c.chunk_id} className="citation" onClick={() => openCitation(c)}>
                    [{i + 1}] {c.source_title}{c.page ? ` · tr.${c.page}` : ""}
                  </button>
                ))}
              </div>
            </div>
          ))}
          {busy && <p className="muted">Đang xử lý...</p>}
        </div>

        <form onSubmit={sendQuestion} className="row">
          <input aria-label="Câu hỏi" placeholder="Hỏi về các nguồn đang bật" value={question}
            onChange={(e) => setQuestion(e.target.value)} disabled={!notebook} />
          <button disabled={busy || !notebook || !question.trim()}>Gửi</button>
        </form>
      </main>

      {/* Cột phải: đoạn gốc của citation */}
      <aside className="panel" aria-label="Bằng chứng">
        <h2>Bằng chứng</h2>
        {evidence ? (
          <>
            <p><b>{evidence.source_title}</b> · đoạn #{evidence.id}{evidence.page ? ` · trang ${evidence.page}` : ""}</p>
            <p className="evidence">{evidence.text}</p>
          </>
        ) : (
          <p className="muted">Bấm vào một trích dẫn [1], [2]... để xem đoạn gốc.</p>
        )}
      </aside>
    </div>
  );
}
