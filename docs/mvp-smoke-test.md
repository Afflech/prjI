# MVP Smoke Test Checklist - Mini NotebookLM

Ngay cap nhat: 2026-12-28
Trang thai: Phases 1-4 verified for local MVP; Phase 5 unit/config & Gemini API checked (Docker runtime check pending); Phase 6 remains target.

## Phase 1 Skeleton

- Backend starts without error.
- `GET /health` returns OK.
- Frontend dev server starts.
- Frontend build succeeds.
- README run commands match real files.

## Phase 2 Backend Core

- Create notebook.
- List notebooks.
- Rename notebook.
- Delete notebook.
- Add pasted text source.
- List sources in a notebook.
- Enable/disable source.
- Send chat question and receive mock answer.
- Read chat history.

## Phase 3 Retrieval

- Ingest TXT/MD or pasted text.
- Ingest PDF with extractable text.
- Ingest PPTX with extractable text.
- Chunk records are created.
- Unicode/Vietnamese query retrieves relevant chunk.
- Query retrieves relevant chunk.
- Citation includes chunk id and source id.
- PDF citation includes page when page metadata is available.
- Disabled source is excluded from retrieval.
- Ingestion failure does not leave a ready source without chunks.
- Image-only PDF reports a clear "no text" error (400).

## Phase 4 Frontend MVP

- User can create/select notebook.
- User can add source.
- User can upload TXT/MD/PDF/PPTX source files.
- Source status is visible.
- User can disable and re-enable source.
- User can ask a question.
- Answer displays citation chips.
- Clicking citation opens evidence panel.
- UI shows loading and error states.

Automated browser flow:

- Run `cd frontend && npm ci && npx playwright install chromium && npm run test:e2e`.
- The Playwright config starts isolated backend/frontend servers and an
  ephemeral SQLite database.
- E2E flows create notebooks, add pasted text or upload Markdown, ask matching
  questions, open citation evidence, and check that disabling a source removes
  its citations.
- The suite has been added and Playwright is installed; its first run still
  needs a Chromium browser binary.

## Latest Validation (2026-12-28)

- `.venv/bin/python -m pytest backend/tests` -> 42 passed (API flow, TXT/MD/PDF/PPTX
  upload, page/slide number, disabled source, rejected uploads, rollback, cascade,
  chunking, BM25, DB cu tu nang cap giu du lieu, Gemini retry/errors, Gemini doc PDF va
  long context (gia lap), cat PDF giu so trang, doc song song, retryDelay / het luot ngay,
  quy tac dinh dang + LaTeX trong prompt, retrieval quality).
- `cd frontend && npm run build` -> passed; `npm run test:e2e` -> 2 passed.
- `.venv/bin/python eval/run_eval.py` (BM25) -> Hit@1 93%, Hit@3 100%, MRR 0.96.
- Docker (2026-12-27, truoc dot cai thien): backend + frontend healthy; API va UI qua
  nginx :8080 OK. Sau dot cai thien moi check `docker compose config --quiet`.
- Gemini that (`gemini-3.6-flash`, 2026-12-27): HTTP 200, citation dung trang; sai model
  -> 502 "sai ten model".
- Gemini that (Gemini 3.5 Flash Lite, user tu chay 2026-12-28): upload Lec09.2-DCT.pdf
  (54 trang) qua Gemini OK; hoi tong quan bai giang va "eye diagram la gi" tra loi dung,
  citation dung trang. Truoc do: gui ca file mot lan -> timeout; doc song song voi
  3.6 Flash -> 429 (het 20 luot/ngay).
- Hien thi theo dong + KaTeX: kiem tra bang anh chup Playwright voi cau tra loi mau.

## Phase 5 Docker/Gemini

- [x] Docker stack starts with mock provider.
- [x] Backend healthcheck passes in Docker.
- [x] Frontend can reach backend from browser.
- [x] Gemini mode without key returns 502 (unit test).
- [x] Gemini key not in URL/logs (header `x-goog-api-key`; log grep 0).
- [x] Gemini live call after refactor (`gemini-3.6-flash`, 2026-12-27).

## Phase 6 Evaluation

- [x] Evaluation set has 20-30 questions (28, `eval/questions.json`).
- [x] Each question has expected source/page/evidence.
- [x] Top-k hit rate script runs (`eval/run_eval.py`, cung chay trong pytest).
- [x] Report records results and known limitations (`reports/phase-6-eval.md`).
