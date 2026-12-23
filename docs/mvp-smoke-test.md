# MVP Smoke Test Checklist - Mini NotebookLM

Ngay cap nhat: 2026-12-23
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
- Image-only PDF reports a clear OCR/configuration message when OCR is disabled.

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

## Latest Validation

- `.venv/bin/python -m pytest backend/tests` -> 19 passed.
- `cd frontend && npm run build` -> passed.
- `docker compose config --quiet` -> passed.
- Gemini API check with `gemini-3.6-flash` -> passed.
- `git diff --check` -> passed.
- API smoke passed for TXT, MD, PDF, and PPTX upload -> chat -> citation ->
  evidence.
- API smoke verified PDF page metadata and unsupported `.ppt` rejection.

## Phase 5 Docker/Gemini

- Docker stack starts with mock provider.
- Backend healthcheck passes in Docker.
- Frontend can reach backend from browser.
- Gemini mode refuses to start without required key.
- Gemini mode does not log secret values.

## Phase 6 Evaluation

- Evaluation set has 20-30 questions.
- Each question has expected source/evidence.
- Top-k hit rate script runs.
- Report records results and known limitations.
