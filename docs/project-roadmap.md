# Project Roadmap - Mini NotebookLM

Ngay cap nhat: 2026-12-28
Trang thai: Phases 1-4 Done; Phase 5 Done (`reports/phase-5.md`); Phase 6 Done (offline). 2026-12-27: refactor toi gian code (xem `PROJECT_PLAN.md` muc 8).

## Phase 0 - Project Docs Baseline

Trang thai: Done.

Muc tieu:

- Tao tai lieu nen dung voi repo moi.
- Dat source of truth truoc khi viet code.

Acceptance:

- Co `README.md`, `docs/design.md`, `docs/project-roadmap.md`,
  `docs/mvp-smoke-test.md`.
- Co report baseline trong `reports/`.
- Khong co docs nao noi app da runnable khi code chua ton tai.

## Phase 1 - Runnable Skeleton

Trang thai: Done.

Muc tieu:

- Backend FastAPI co `/health`.
- Frontend React/Vite app shell.
- Cau truc thu muc dau tien.

Acceptance:

- Backend health endpoint tra OK.
- Frontend dev/build chay duoc.
- README co run instructions that su dung duoc cho skeleton.

## Phase 2 - Backend Core

Trang thai: Done.

Muc tieu:

- SQLite schema va API cho notebook/source/chat mock.

Acceptance:

- Tao notebook -> them pasted source -> chat mock -> doc history thanh cong.
- Co smoke test backend core.

## Phase 3 - Ingestion And Retrieval

Trang thai: Done.

Muc tieu:

- Ingest pasted text va TXT/MD/PDF/PPTX upload.
- PDF/PPTX citation giu so trang/slide.
- PDF scan (chi co anh) bao loi ro rang; OCR ngoai scope.
- Chunking, Unicode retrieval, hash embedding, citation/evidence API.

Acceptance:

- Cau hoi retrieve duoc chunk lien quan.
- Citation tro ve chunk/source/page neu co.
- Disabled source khong duoc retrieve.
- TXT/MD/PDF/PPTX upload retrieve duoc noi dung tieng Viet/Unicode.

## Phase 4 - Frontend MVP

Trang thai: Done.

Muc tieu:

- UI 3 cot cho sources, chat, evidence.

Acceptance:

- Browser flow notebook -> source -> chat -> citation -> evidence chay duoc.
- Co loading/error state co ban.
- Upload UI noi vao TXT/MD/PDF/PPTX endpoint backend.

Tien do:

- UI 3 cot, notebook CRUD, source paste/upload/toggle/delete, chat citation
  chips, evidence panel, va Vite API proxy da duoc implement.
- Audit fixes cho UX no-citation, evidence state, composer layout, va reload
  state da duoc implement.
- Playwright E2E flow cho notebook -> pasted source -> chat -> citation ->
  evidence va disabled-source behavior: 2 passed (2026-12-27).
- Build frontend, backend regression tests, va smoke API pass.
- TXT/MD/PDF/PPTX citation/evidence flow da duoc verify. Retrieval quality van
  la known limitation (do bang `eval/run_eval.py`).

## Phase 5 - Docker And Gemini

Trang thai: Done (2026-12-27), Gemini live OK voi `gemini-3.6-flash`.
E2E Phase 4: 2 passed.

Muc tieu:

- Docker/Compose cho app (`docker-compose.yml`, `backend/Dockerfile`,
  `frontend/Dockerfile`, `frontend/nginx.conf`, `scripts/docker-up.sh`,
  `scripts/docker-down.sh`).
- Gemini provider (`backend/app/llm.py`, `backend/tests/test_llm_provider.py`).

Acceptance:

- Docker stack healthy voi mock provider (da check `docker compose config --quiet`; can chay `./scripts/docker-up.sh` de xac nhan runtime).
- Gemini config/dependency duoc verify khi bat Gemini (unit tests pass; 2026-12-27 verify live API voi `gemini-3.6-flash`).

## Phase 6 - Evaluation And Demo Release

Trang thai: Done (2026-12-27). Hit@3 96%, Hit@1 71%, MRR 0.82 tren 28 cau
(`reports/phase-6-eval.md`); checklist demo `docs/demo-checklist.md`.
2026-12-28 doi sang BM25: Hit@1 93%, Hit@3 100%, MRR 0.96.

Muc tieu:

- Demo sources, evaluation questions, top-k hit rate script, demo report.

Acceptance:

- Co so lieu evaluation.
- Co checklist demo local/Docker.

## Sau Phase 6 - Cai thien khi dung that (2026-12-28)

Trang thai: Done. Bao cao: `reports/phase-6-followup.md`.

- `scripts/backend.sh` tu nap `.env`; retrieval doi sang BM25 + stopword; DB tu nang
  cap (bo cot embedding, giu du lieu).
- Gemini doc PDF (ca hinh, cong thuc), cat 8 trang/phan; long context cho tai lieu
  nho (<= 120k ky tu), `keep_cited()` chi giu citation duoc nhac.
- Rate limit ban free: cho theo `retryDelay`, 429 het luot ngay bao ngay,
  `GEMINI_PDF_PARALLEL`; khuyen nghi Gemini 3.5 Flash Lite.
- Cau tra loi hien theo dong co thut le, cong thuc ve bang KaTeX.
- Kiem tra: 42 passed, E2E 2 passed, build OK; user thu that voi Flash Lite OK.
