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
  - Chạy backend/test với `LLM_PROVIDER=gemini` (gọi API thật ra ngoài)
  - `git push`, `gh ...`
- Mặc định làm việc offline: `LLM_PROVIDER=mock`. Test phải chạy được không cần mạng.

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
**File này chỉ ở local** (đã nằm trong `.gitignore`): không `git add -f`, không nhắc tới nó trong README/docs được push.

- **Backend** (`backend/app/`, FastAPI + SQLite, venv `.venv/`):
  - `main.py` — toàn bộ REST API + Pydantic input models + SQL trực tiếp.
  - `db.py` — schema 4 bảng (notebooks, sources, chunks, messages), `connect()`, `to_dict()`.
    DB path qua `NOTEBOOKLM_DB_PATH`, mặc định `backend/data/app.db`.
  - `ingest.py` — `file_type`, `extract_pages` (TXT/MD/PDF/PPTX; PDF + gemini → `read_pdf_with_gemini`: cắt 8 trang/phần, `GEMINI_PDF_PARALLEL` phần cùng lúc, mặc định 1), `chunk_text`
    (90 từ, overlap 20), `save_source` (1 transaction).
  - `retrieval.py` — `tokenize`, `keywords` (bỏ stopword Anh/Việt), `bm25_scores`, `enabled_chunks`,
    `fits_full_context` (≤ 120k ký tự), `search` (top 3). `main.chat`: gemini + tài liệu nhỏ → gửi nguyên tài liệu.
    (Thay hash embedding bằng BM25 ngày 2026-12-28; `db.py` có `SCHEMA_VERSION`, DB cũ tự bỏ cột embedding, giữ dữ liệu.)
  - `llm.py` — `generate_answer` → (answer, citations): mock (mặc định) | gemini; `keep_cited` (chỉ giữ + đánh số lại
    citation được nhắc); `gemini_read_pdf` (gửi PDF inline, nhận JSON từng trang, timeout 180s);
    `gemini_generate`; `send_with_retry` (429/500/503 thử lại 3 lần, chờ theo `retryDelay` của Gemini, 429 hết lượt ngày → báo ngay,
    timeout 60s); `ERROR_MESSAGES` dịch mã lỗi; trả lời rỗng / không phải JSON → lỗi; lỗi → `RuntimeError` → 502.
    (Đã thử thêm Groq 2026-12-28 rồi gỡ: user không tạo được tài khoản Groq.)
- **Frontend** (`frontend/src/`, React + Vite): `App.jsx` (3 cột; `AnswerText` hiện theo dòng + thụt lề,
  `MathText` vẽ LaTeX `$...$`/`$$...$$` bằng KaTeX), `api.js`, `styles.css`.
- **Tests**: `backend/tests/test_api.py` (qua HTTP), `test_units.py` (từng hàm), `test_eval.py` (chất lượng retrieval).
- **Eval**: `demo_sources/` (4 file mẫu), `eval/questions.json` (28 câu), `eval/run_eval.py`, `eval/make_demo_sources.py`.
- **E2E**: Playwright `frontend/e2e/` (2 test, pass).
- **Docker**: `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` + `nginx.conf`.

## Lệnh thường dùng (offline)

```bash
./scripts/backend.sh                       # chạy backend :8000 (PORT=... để đổi)
.venv/bin/python -m pytest backend/tests   # backend tests (hiện 42 passed)
cd frontend && npm run dev                 # frontend dev
cd frontend && npm run build               # build check
cd frontend && npm run test:e2e            # E2E, Chromium đã cài (2 passed)
.venv/bin/python eval/run_eval.py          # đo retrieval: Hit@1 / Hit@3 / MRR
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

## Trạng thái hiện tại (2026-12-28)

Cả 6 phase đều **Done**. Sau đó có đợt cải thiện khi dùng thật (2026-12-28, `reports/phase-6-followup.md`).

| Phase | Bằng chứng |
|---|---|
| 0–4 MVP local + E2E | `npm run test:e2e` 2 passed |
| 5 Docker + Gemini | `reports/phase-5.md`: 2 container healthy; Gemini thật OK (`gemini-3.6-flash`) |
| 6 Evaluation + demo | `reports/phase-6-eval.md` (BM25: Hit@1 93%, Hit@3 100%, MRR 0.96); `docs/demo-checklist.md` |
| 6 (tiếp) dùng thật | `reports/phase-6-followup.md`: BM25, Gemini đọc PDF, long context, rate limit, KaTeX; 42 test |

Lưu ý khi làm tiếp:
- `docker compose` tự đọc `.env` → chỉ dùng `docker compose config --quiet` (bản không `--quiet` in secret).
- Test Gemini thật: key ở `.env`. Chỉ nạp `.env` vào lệnh test khi user cho phép, không bao giờ in key;
  hoặc đưa user lệnh `! ...` tự chạy. Gemini free hay trả 503/429 (đã có thử lại) và mất 5–30 giây/câu.
- Hạn mức free của user (AI Studio): Gemini 3.6 Flash 5 lượt/phút, 20 lượt/ngày (quá ít);
  Gemini 3.5 Flash Lite 15 lượt/phút, 500 lượt/ngày → user dùng Lite + `GEMINI_PDF_PARALLEL=3`.
  Mỗi lượt gọi Gemini đều tốn hạn mức: đừng gọi thật khi user chưa cho phép.
- Sửa retrieval → chạy lại `eval/run_eval.py`, cập nhật `reports/phase-6-eval.md`; `test_eval.py` chặn hồi quy.

## Việc có thể làm thêm (chỉ khi user yêu cầu)

- Model embedding thật (hiểu nghĩa, hỏi chéo ngôn ngữ): cần mạng/API, mất tính offline.

## Known limitations

- BM25 chỉ so mặt chữ: không hiểu từ đồng nghĩa, không hỏi chéo ngôn ngữ (hỏi tiếng Việt trên tài liệu
  tiếng Anh); tiếng Việt tách theo âm tiết.
- PDF scan chỉ đọc được khi dùng Gemini (mock dùng `pypdf`, chỉ lấy chữ). Không hỗ trợ DOCX, URL, đăng nhập.
- Gemini đọc PDF có thể chép sai/bỏ sót; eval chỉ đo BM25, chưa đo câu trả lời của Gemini.
