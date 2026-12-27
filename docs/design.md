# Design - Mini NotebookLM

Ngay cap nhat: 2026-12-27
Trang thai: Local MVP Done; da refactor toi gian (xem `PROJECT_PLAN.md` muc 8).
Giai thich chi tiet tung ham: `docs/giai-thich-code.md`.

## 1. Product Goal

Sinh vien hoi dap tren tai lieu hoc tap cua minh. Moi cau tra loi dua tren source
da them vao notebook va co citation de kiem chung.

## 2. Architecture

```
React (frontend/src/App.jsx) --HTTP/JSON--> FastAPI (backend/app/main.py) --> SQLite
                                               |- ingest.py     extract + chunk + save
                                               |- retrieval.py  tokenize + embed + search
                                               |- llm.py        mock | gemini
```

- `main.py`: khai bao toan bo REST API, validate input bang Pydantic, SQL truc tiep
  cho CRUD don gian.
- `db.py`: schema, `connect()` (bat `PRAGMA foreign_keys`), `to_dict()`.
- Moi request mo mot ket noi SQLite qua `Depends(get_db)`.

## 3. Database

- `notebooks(id, title, created_at)`
- `sources(id, notebook_id, title, type, enabled, created_at)`
- `chunks(id, source_id, page, text, embedding)`
- `messages(id, notebook_id, role, content, citations, created_at)`

Khoa ngoai `ON DELETE CASCADE`: xoa notebook/source thi du lieu con tu xoa theo.

## 4. Ingestion

1. `file_type()` tu duoi file: txt/md/markdown/pdf/pptx; khac -> 415.
2. `extract_pages()` -> list `(page, text)`. PDF dung `pypdf` (page = so trang),
   PPTX dung `python-pptx` (page = so slide), TXT/MD decode UTF-8 (page = None).
3. `chunk_text()` cat 90 tu/chunk, overlap 20 tu.
4. `save_source()` luu source + chunk + embedding trong mot transaction.

Gioi han: file 10 MB, text dan 200k ky tu, cau hoi 2000 ky tu.

## 5. Retrieval

- Hash embedding 256 chieu: moi token bam bang `crc32` vao mot o, dem, chuan hoa L2.
- Chi xet chunk thuoc notebook va source `enabled = 1`.
- Loc chunk khong co token chung voi cau hoi (tranh va cham hash).
- Diem = cosine (= tich vo huong vi da chuan hoa); lay top 3 lam citation
  `{chunk_id, source_id, source_title, page, quote, score}`.

## 6. LLM

- `LLM_PROVIDER=mock` (mac dinh): ghep 2 doan trich tot nhat, chay offline.
- `LLM_PROVIDER=gemini`: goi `generateContent` bang `urllib`, key qua header
  `x-goog-api-key`, prompt yeu cau chi tra loi theo doan trich va ghi `[n]`.
- Khong co citation -> tra "Khong tim thay..." ma khong goi LLM.
- Cau hinh sai / goi API loi -> HTTP 502, khong fallback ve mock.
- 429/500/503 (loi tam thoi) -> cho 2s, 4s, thu toi da 3 lan; timeout 60s; ma loi doi
  sang cau tieng Viet (`ERROR_MESSAGES`); tra loi rong / khong phai JSON -> loi.
- LLM nhan tron chunk (khong cat) de du ngu canh.

## 7. Frontend

3 cot: notebook + nguon | chat | bang chung. Mot component `App` giu state; ham
`run()` bao moi loi goi API (busy + error). `api.js` la wrapper `fetch`.

## 8. Non-goals

OCR cho PDF scan, DOCX, URL ingestion, auth, production deployment, study guide,
saved notes.
