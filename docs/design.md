# Design - Mini NotebookLM

Ngay cap nhat: 2026-12-28
Trang thai: Local MVP Done; da refactor toi gian (`PROJECT_PLAN.md` muc 8); cai thien
sau khi dung that 2026-12-28 (muc 9, 10; `reports/phase-6-followup.md`).

## 1. Product Goal

Sinh vien hoi dap tren tai lieu hoc tap cua minh. Moi cau tra loi dua tren source
da them vao notebook va co citation de kiem chung.

## 2. Architecture

```
React (frontend/src/App.jsx) --HTTP/JSON--> FastAPI (backend/app/main.py) --> SQLite
                                               |- ingest.py     extract + chunk + save
                                               |- retrieval.py  tokenize + BM25 + search
                                               |- llm.py        mock | gemini
```

- `main.py`: khai bao toan bo REST API, validate input bang Pydantic, SQL truc tiep
  cho CRUD don gian.
- `db.py`: schema, `connect()` (bat `PRAGMA foreign_keys`), `to_dict()`.
- Moi request mo mot ket noi SQLite qua `Depends(get_db)`.

## 3. Database

- `notebooks(id, title, created_at)`
- `sources(id, notebook_id, title, type, enabled, created_at)`
- `chunks(id, source_id, page, text)`
- `messages(id, notebook_id, role, content, citations, created_at)`

Khoa ngoai `ON DELETE CASCADE`: xoa notebook/source thi du lieu con tu xoa theo.
`PRAGMA user_version` luu `SCHEMA_VERSION` (hien la 2). DB cu (v1, con cot
`chunks.embedding`) duoc `init_db()` tu nang cap bang `ALTER TABLE ... DROP COLUMN`,
giu nguyen du lieu.

## 4. Ingestion

1. `file_type()` tu duoi file: txt/md/markdown/pdf/pptx; khac -> 415.
2. `extract_pages()` -> list `(page, text)`. PDF dung `pypdf` (page = so trang),
   PPTX dung `python-pptx` (page = so slide), TXT/MD decode UTF-8 (page = None).
   Khi `LLM_PROVIDER=gemini`, PDF duoc gui nguyen cho Gemini (`inline_data`,
   `application/pdf`); Gemini chep lai chu, viet cong thuc dang chu, mo ta hinh/do thi
   tung trang, tra JSON `[{page, text}]` (`gemini_read_pdf`, timeout 180s). PDF duoc cat
   moi phan 8 trang (`split_pdf`), doc `GEMINI_PDF_PARALLEL` phan cung luc (`read_pdf_with_gemini`, mac dinh 1 = lan luot;
   model 5 luot/phut ma doc song song bi 429, Flash Lite 15 luot/phut de 3), cong lai
   so trang that; gui ca file 54 trang mot lan bi qua thoi gian cho. Ly do: slide
   bai giang phan lon la hinh (vi du Lec09.2: 54 trang, 151 anh, pypdf chi lay duoc
   ~9k ky tu). Goi trong `run_in_threadpool` de khong chan event loop; loi -> 502,
   khong tu quay ve pypdf. nginx `proxy_read_timeout 900s`.
3. `chunk_text()` cat 90 tu/chunk, overlap 20 tu.
4. `save_source()` luu source + chunk trong mot transaction.

Gioi han: file 10 MB, text dan 200k ky tu, cau hoi 2000 ky tu.

## 5. Retrieval

- BM25 (thay hash embedding ngay 2026-12-28): Hit@1 71% -> 93%, Hit@3 96% -> 100%.
- `keywords()`: tach tu (NFC + casefold), bo tu < 2 ky tu va stopword Anh/Viet
  ("the", "is", "la", "cua"...).
- Chi xet chunk thuoc notebook va source `enabled = 1`.
- Diem moi chunk = tong theo tu khoa cua cau hoi: IDF (tu hiem diem cao) x TF bao hoa
  (K1 = 1.5) co chuan hoa do dai chunk (B = 0.75). Tinh luc hoi tren cac chunk dang bat,
  khong luu vector trong DB.
- Bo chunk diem 0 (khong co tu khoa chung); lay top 3 lam citation
  `{chunk_id, source_id, source_title, page, quote, score}`.
- Long context (giong NotebookLM): voi Gemini, neu tong text cac source dang bat
  <= `FULL_CONTEXT_CHARS` (120k ky tu, ~30k token) thi gui NGUYEN tai lieu thay vi top 3,
  nen cau hoi tong quat ("bai nay noi gi") van tra loi duoc. Lon hon -> RAG bang BM25.
  Mock luon dung BM25.

## 6. LLM

- `LLM_PROVIDER=mock` (mac dinh): ghep 2 doan trich tot nhat, chay offline.
- `LLM_PROVIDER=gemini`: goi `generateContent` bang `urllib`, key qua header
  `x-goog-api-key`. Prompt: tra loi theo tai lieu, ghi `[n]` sau moi y; kien thuc ngoai
  tai lieu phai noi ro la bo sung va khong ghi nguon; chao hoi tra loi ngan.
- `keep_cited()`: chi giu cac doan model nhac toi, danh so lai [1], [2]... theo thu tu
  xuat hien (bo so khong ton tai), nen gui 80 doan van chi hien vai citation.
- Khong co doan nao (khong co source dang bat / BM25 khong khop) -> "Khong tim thay..."
  ma khong goi LLM.
- Cau hinh sai / goi API loi -> HTTP 502, khong fallback ve mock.
- 429/500/503 (loi tam thoi) -> cho theo `retryDelay` trong noi dung loi Gemini (vd "37s",
  toi da 65s), khong co thi cho 2s, 4s; thu toi da 3 lan. 429 co `PerDay` (het luot
  trong ngay) -> bao loi ngay; timeout 60s; ma loi doi
  sang cau tieng Viet (`ERROR_MESSAGES`); tra loi rong / khong phai JSON -> loi.
- LLM nhan tron chunk (khong cat) de du ngu canh.

## 7. Frontend

3 cot: notebook + nguon | chat | bang chung. Mot component `App` giu state; ham
`run()` bao moi loi goi API (busy + error). `api.js` la wrapper `fetch`.
`AnswerText` hien cau tra loi theo tung dong: dau cach dau dong = muc thut le, dong
danh sach ("- ", "1. ") thut le treo. Prompt yeu cau Gemini tra van ban thuan (khong
Markdown, khong loi chao, moi y 1-2 nguon); backend bo `**` con sot.
Cong thuc: Gemini viet LaTeX trong `$...$` / `$$...$$`; `MathText` cat theo regex va ve
bang thu vien KaTeX (`katex.renderToString`, `throwOnError: false`: LaTeX sai hien chu do).

## 8. Non-goals

OCR offline cho PDF scan (chi doc duoc khi dung Gemini), DOCX, URL ingestion, auth,
production deployment, study guide, saved notes.
