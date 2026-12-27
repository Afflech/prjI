# Mini NotebookLM

Web app hỏi đáp trên tài liệu học tập (source-grounded Q&A), làm cho Project I.
Người dùng tạo notebook, thêm nguồn (dán text, TXT/MD/PDF/PPTX), rồi chat. Câu trả lời
có citation trỏ về đúng đoạn gốc (kèm số trang/slide nếu có).

- **Giải thích code, ôn vấn đáp:** `docs/giai-thich-code.md`
- **Kế hoạch / tiến độ:** `PROJECT_PLAN.md`, `docs/project-roadmap.md`
- **Đánh giá chất lượng retrieval:** `reports/phase-6-eval.md` (Hit@3 = 96% trên 28 câu)
- **Kịch bản demo:** `docs/demo-checklist.md`

## Tính năng

- Tạo, đổi tên, xóa notebook.
- Thêm nguồn: dán text, upload `.txt` `.md` `.pdf` `.pptx` (PDF/PPTX giữ số trang/slide).
- Bật/tắt từng nguồn: nguồn tắt không được dùng khi chat.
- Chat có lưu lịch sử theo notebook, mỗi câu trả lời có citation `[1] [2]`.
- Bấm citation để xem đoạn gốc ở cột "Bằng chứng".
- LLM: `mock` (mặc định, chạy offline) hoặc `gemini`.

## Cấu trúc

```
backend/app/
  main.py       API (FastAPI)
  db.py         SQLite: schema + kết nối
  ingest.py     đọc file -> cắt chunk -> lưu
  retrieval.py  embedding + tìm chunk liên quan
  llm.py        sinh câu trả lời (mock / Gemini)
backend/tests/  pytest
frontend/src/
  App.jsx       giao diện 3 cột
  api.js        hàm gọi backend
frontend/e2e/   Playwright E2E
demo_sources/   tài liệu mẫu để demo và đánh giá
eval/           bộ câu hỏi + script đo Hit@k
```

## Chạy local

Lần đầu:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
cd frontend && npm install
```

Chạy:

```bash
./scripts/backend.sh          # backend tại http://127.0.0.1:8000 (đổi port: PORT=8010 ...)
cd frontend && npm run dev    # giao diện tại http://127.0.0.1:5173, tự proxy /api sang backend
```

Kiểm tra:

```bash
.venv/bin/python -m pytest backend/tests   # backend tests
cd frontend && npm run build               # build frontend
cd frontend && npm run test:e2e            # E2E, cần đã chạy `npx playwright install chromium`
.venv/bin/python eval/run_eval.py          # đo chất lượng retrieval (Hit@1, Hit@3, MRR)
```

## Dùng Gemini

```bash
cp .env.example .env    # điền LLM_PROVIDER=gemini và GEMINI_API_KEY (lấy ở AI Studio)
```

Chạy local không qua Docker thì export các biến này trước `./scripts/backend.sh`.
Bản free hay quá tải và mỗi câu mất khoảng 13–30 giây. Lỗi tạm thời (429/500/503) được thử lại
tối đa 3 lần; vẫn lỗi thì chat trả `502` kèm lý do dễ hiểu (không âm thầm quay về mock).

## Docker

```bash
cp .env.example .env
./scripts/docker-up.sh     # frontend :8080, backend :8000
./scripts/docker-down.sh
```

## Ví dụ API

```bash
curl -X POST localhost:8000/api/notebooks -H 'content-type: application/json' -d '{"title":"Cấu trúc dữ liệu"}'
curl -X POST localhost:8000/api/notebooks/1/sources -H 'content-type: application/json' \
  -d '{"title":"Trees","content":"AVL trees rotate to stay balanced."}'
curl -X POST 'localhost:8000/api/notebooks/1/sources/upload?filename=notes.pdf' --data-binary @notes.pdf
curl -X POST localhost:8000/api/notebooks/1/chat -H 'content-type: application/json' \
  -d '{"question":"How do AVL trees stay balanced?"}'
```
