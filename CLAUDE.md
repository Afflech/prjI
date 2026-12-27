# CLAUDE.md — Mini NotebookLM

Hướng dẫn cho Claude Code khi làm việc trong repo này. Đọc hết file này trước khi làm gì.

## ⛔ Quy tắc bắt buộc (không có ngoại lệ nếu chưa được user cho phép rõ ràng)

### 1. Chỉ đọc dự án này, ở local máy này — không đọc data của account

- Chỉ đọc/ghi file nằm trong `/data/prj/notbooklm`. Không đọc thư mục home,
  các project khác, hay file hệ thống ngoài repo, trừ khi cần chạy tool chuẩn
  (python, node, docker) cho chính repo này.
- **Không** dùng các tool/connector truy cập data của account user: Claude
  artifacts, Claude Docs, Fleets, Google Drive/Gmail/Calendar, Slack, Notion,
  memory của account, v.v. Không list/đọc artifact hay doc của account.
- Không đọc secret: **không mở `.env`** (chỉ dùng `.env.example` để biết biến
  nào tồn tại). Không in, log, hay ghi API key vào report/commit.
- Không đọc nội dung database người dùng (`backend/data/app.db`) trừ khi user
  yêu cầu. Test/E2E đã dùng DB tạm riêng.

### 2. Không fetch ra internet — cần search gì thì hỏi user

- **Không** dùng WebSearch, WebFetch, agent `web-fetch`, hay `curl`/`wget` tới
  địa chỉ ngoài máy. Cần tra tài liệu, version, lỗi lạ → **dừng lại và hỏi user**.
- Chỉ được gọi `localhost` / `127.0.0.1` (ví dụ `curl http://127.0.0.1:8000/health`).
- Các lệnh cần mạng phải **hỏi user trước** khi chạy:
  - `pip install ...`, `npm install` / `npm ci`
  - `npx playwright install chromium`
  - `./scripts/docker-up.sh` / `docker compose build|pull` (kéo base image)
  - Chạy backend với `LLM_PROVIDER=gemini` hoặc `EMBEDDING_PROVIDER=openai`
    (gọi API thật ra ngoài)
  - `git push`, `gh ...`
- Mặc định làm việc offline: `LLM_PROVIDER=mock`, `EMBEDDING_PROVIDER=hash`.
  Test phải chạy được không cần mạng.

## Dự án là gì

Mini NotebookLM: web app hỏi đáp học tập dựa trên tài liệu (source-grounded Q&A).
User tạo notebook → thêm source (paste text, TXT/MD/PDF/PPTX) → chat trên các
source đang bật → câu trả lời có citation trỏ về chunk/page gốc, xem trong
evidence panel.

**Source of truth:** `PROJECT_PLAN.md` (đọc trước mỗi đợt code / update tiến độ /
audit). Tham khảo thêm `docs/design.md`, `docs/project-roadmap.md`,
`docs/mvp-smoke-test.md`, `reports/`.

## Kiến trúc (đã refactor tối giản 2026-12-27 — giữ code ngắn, dễ giải thích)

User sẽ bị **vấn đáp** về code: mỗi hàm phải giải thích được, ưu tiên code đơn giản
viết tay được, không thêm lớp trừu tượng/thư viện thừa. Giải thích chi tiết từng hàm
và câu hỏi hay gặp: `docs/giai-thich-code.md` — sửa code thì cập nhật file này.

- **Backend** (`backend/app/`, FastAPI + SQLite, venv `.venv/`):
  - `main.py` — toàn bộ REST API + Pydantic input models + SQL trực tiếp.
  - `db.py` — schema 4 bảng (notebooks, sources, chunks, messages), `connect()`, `to_dict()`.
    DB path qua `NOTEBOOKLM_DB_PATH`, mặc định `backend/data/app.db`.
  - `ingest.py` — `file_type`, `extract_pages` (TXT/MD/PDF/PPTX), `chunk_text`
    (90 từ, overlap 20), `save_source` (1 transaction).
  - `retrieval.py` — `tokenize`, `embed` (hash crc32, 256 chiều), `cosine`, `search` (top 3).
  - `llm.py` — `generate_answer`: mock (mặc định) | gemini; lỗi → `RuntimeError` → 502.
- **Frontend** (`frontend/src/`, React + Vite): `App.jsx` (3 cột), `api.js`, `styles.css`.
- **Tests**: `backend/tests/test_api.py` (qua HTTP), `test_units.py` (từng hàm).
- **E2E**: Playwright `frontend/e2e/` (chưa chạy được: thiếu Chromium).
- **Docker**: `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` + `nginx.conf`.

## Lệnh thường dùng (offline)

```bash
./scripts/backend.sh                       # chạy backend :8000 (PORT=... để đổi)
.venv/bin/python -m pytest backend/tests   # backend tests (hiện 18 passed)
cd frontend && npm run dev                 # frontend dev
cd frontend && npm run build               # build check
cd frontend && npm run test:e2e            # E2E (cần Chromium đã cài sẵn)
docker compose config --quiet              # validate compose, không cần mạng
git diff --check                           # check whitespace trước khi commit
```

## Quy ước làm việc

- Đọc `PROJECT_PLAN.md` trước; nếu scope thay đổi, cập nhật `PROJECT_PLAN.md`
  trước hoặc cùng lúc với code/report.
- Phân biệt rõ "target trong plan" và "code/test đã tồn tại". Không ghi một tính
  năng là Done nếu chưa có file/code/test tương ứng và chưa chạy verify.
- Trạng thái phase: Planned / In progress / Done / Blocked.
- Báo cáo tiến độ/audit mới đặt trong `reports/` (đặt tên `phase-N-*.md`).
- Khi đổi trạng thái, đồng bộ cả `PROJECT_PLAN.md`, `docs/project-roadmap.md`,
  `docs/design.md`, `docs/mvp-smoke-test.md`, `README.md`.
- Docs hiện viết tiếng Việt không dấu (plan/roadmap/design) — giữ phong cách đó
  khi sửa các file này.
- Không thêm tính năng ngoài MVP (DOCX, URL ingestion, auth, saved notes, study
  guide, production deploy) nếu user chưa yêu cầu.
- Commit/push chỉ khi user yêu cầu. Không commit `.env`.

## Trạng thái hiện tại (2026-12-27)

- Đã refactor tối giản backend/frontend (xem `PROJECT_PLAN.md` mục 8).

- Phase 0–4: **Done** (backend core, ingestion/retrieval, frontend MVP, E2E spec đã viết).
- Phase 5 (Docker + Gemini): **In progress** — code xong, unit test pass,
  `docker compose config` pass; chưa verify runtime container.
- Phase 6 (Evaluation + demo release): **Planned**.

## Việc cần làm (TODO)

### Phase 4 — còn sót
- [ ] Chạy Playwright E2E lần đầu (`npm run test:e2e`). Bị chặn: chưa có
      Chromium binary → **hỏi user** trước khi `npx playwright install chromium`.
- [ ] Ghi kết quả E2E vào `docs/mvp-smoke-test.md` và report.

### Phase 5 — hoàn tất Docker/Gemini
- [ ] Chạy `./scripts/docker-up.sh` (cần mạng để kéo image → **hỏi user**),
      verify healthcheck backend + frontend đều `healthy` với mock provider.
- [ ] Verify từ browser: frontend (`:8080`) gọi được backend qua nginx proxy.
- [ ] Kiểm tra lại Gemini live sau refactor (key giờ gửi qua header) — cần mạng + key, **hỏi user**.
- [ ] Smoke checklist Phase 5: Gemini mode thiếu key → lỗi rõ ràng (502);
      xác nhận không log giá trị secret.
- [ ] Viết `reports/phase-5.md`, chuyển Phase 5 sang Done trong plan/roadmap/docs.

### Phase 6 — Evaluation và demo release
- [ ] Tạo demo sources trong `demo_sources/` (TXT/MD/PDF/PPTX, có tiếng Việt).
- [ ] Tạo bộ 20–30 câu hỏi evaluation trong `eval/`, mỗi câu gắn expected
      source / page / evidence.
- [ ] Viết script đo top-k hit rate (chạy offline với hash embedding, dùng DB tạm).
- [ ] Viết báo cáo evaluation có số liệu + known limitations vào `reports/`.
- [ ] Checklist demo local và Docker; danh sách việc tồn đọng trước release.

### Known limitations (chấp nhận, chỉ cải thiện nếu user yêu cầu)
- Retrieval bằng hash embedding + token gate còn thô, ranking chunk chưa tốt.
- Không hỗ trợ PDF scan (OCR đã bỏ khỏi scope khi refactor).
