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

## Hướng dẫn chạy

### Yêu cầu

| Công cụ | Phiên bản | Dùng cho |
|---|---|---|
| Python | 3.12 | backend |
| Node.js + npm | Node 22 trở lên | frontend |
| Docker + Docker Compose | tùy chọn | chạy cả app bằng một lệnh |

Mọi lệnh dưới đây chạy từ **thư mục gốc của dự án** (thư mục chứa file `README.md` này).

### Cách 1: Chạy local (khuyên dùng khi phát triển)

**Bước 1. Cài đặt (chỉ làm lần đầu, cần mạng)**

```bash
python3 -m venv .venv                                         # tạo môi trường Python riêng
.venv/bin/python -m pip install -r backend/requirements-dev.txt
cd frontend && npm install && cd ..
```

**Bước 2. Chạy backend: mở terminal thứ nhất**

```bash
./scripts/backend.sh
```

Thấy dòng `Uvicorn running on http://127.0.0.1:8000` là được. Kiểm tra nhanh:
mở http://127.0.0.1:8000/health, phải thấy `{"status":"ok"}`.
Cổng 8000 bị chiếm thì đổi cổng: `PORT=8010 ./scripts/backend.sh`, nhưng khi đó phải chạy frontend
với `BACKEND_URL=http://127.0.0.1:8010 npm run dev`.

**Bước 3. Chạy giao diện: mở terminal thứ hai** (để terminal thứ nhất vẫn chạy)

```bash
cd frontend
npm run dev
```

Mở trình duyệt tại **http://127.0.0.1:5173**. Vite tự chuyển các request `/api` sang backend.

**Bước 4. Dùng thử**

1. Gõ tên vào ô "Notebook mới" rồi bấm **Tạo**.
2. Ở mục **Tải tệp lên** (cột trái), bấm nút chọn file và chọn một file trong thư mục `demo_sources/`,
   ví dụ `cau-truc-du-lieu.md`.
3. Hỏi: *"Cây AVL dùng phép xoay nào để khôi phục cân bằng?"* rồi bấm **Gửi**.
4. Bấm vào trích dẫn `[1]` để xem đoạn gốc ở cột "Bằng chứng" bên phải.

Kịch bản demo đầy đủ: `docs/demo-checklist.md`.

**Dừng:** bấm `Ctrl+C` ở cả hai terminal. Dữ liệu được lưu trong `backend/data/app.db`;
muốn làm lại từ đầu thì xóa file đó khi backend đang tắt.

### Cách 2: Chạy bằng Docker

```bash
cp .env.example .env          # chỉ làm lần đầu
./scripts/docker-up.sh        # build và chạy; lần đầu cần mạng để tải image
docker compose ps             # đợi cả backend và frontend báo "healthy"
```

Mở **http://127.0.0.1:8080**. Dừng bằng `./scripts/docker-down.sh`; dữ liệu vẫn được giữ trong
Docker volume `backend_data`.

### Dùng Gemini thay cho câu trả lời mock

Mặc định app chạy chế độ `mock`: không gọi AI, chỉ ghép các đoạn trích, chạy được không cần mạng.
Muốn câu trả lời bằng AI thật:

1. Lấy API key miễn phí ở Google AI Studio.
2. Tạo file `.env` (đừng commit file này):
   ```bash
   cp .env.example .env
   ```
   rồi sửa hai dòng trong `.env`:
   ```
   LLM_PROVIDER=gemini
   GEMINI_API_KEY=<key của bạn>
   ```
3. Chạy lại backend:
   - **Local:** `set -a && . ./.env && set +a && ./scripts/backend.sh` (nạp `.env` rồi mới chạy backend)
   - **Docker:** `./scripts/docker-up.sh` (Docker Compose tự đọc `.env`)

Bản free hay quá tải và mỗi câu mất khoảng 5–30 giây. Lỗi tạm thời (429/500/503) được thử lại tối
đa 3 lần; vẫn lỗi thì giao diện hiện lý do dễ hiểu (ví dụ "server đang quá tải"), app không âm thầm
quay về mock. Báo "sai tên model" thì đổi `GEMINI_MODEL` trong `.env`.

### Chạy test

```bash
.venv/bin/python -m pytest backend/tests     # backend: 28 test, chạy offline
.venv/bin/python eval/run_eval.py            # đo chất lượng tìm kiếm (Hit@1, Hit@3, MRR)
cd frontend && npm run build                 # kiểm tra build frontend
cd frontend && npm run test:e2e              # test trình duyệt; lần đầu chạy: npx playwright install chromium
```

E2E tự bật backend và frontend riêng trên cổng khác, dùng DB tạm, nên không đụng dữ liệu thật.

### Sự cố thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `Chưa tìm thấy virtualenv` khi chạy `backend.sh` | Chưa làm Bước 1 |
| `address already in use` | Cổng đang bị chiếm: tắt chương trình kia, hoặc đổi cổng (xem Bước 2) |
| Giao diện báo lỗi khi tạo notebook | Backend chưa chạy (Bước 2) |
| Upload PDF báo "không có text" | PDF scan (chỉ có ảnh); app không hỗ trợ OCR |
| Lỗi SQL lạ sau khi cập nhật code | DB tạo từ schema cũ: tắt backend, xóa `backend/data/app.db` |
| Chat báo lỗi Gemini | Đọc lý do trong thông báo: thiếu key, sai tên model, hoặc server quá tải (thử lại sau) |

## Ví dụ API

```bash
curl -X POST localhost:8000/api/notebooks -H 'content-type: application/json' -d '{"title":"Cấu trúc dữ liệu"}'
curl -X POST localhost:8000/api/notebooks/1/sources -H 'content-type: application/json' \
  -d '{"title":"Trees","content":"AVL trees rotate to stay balanced."}'
curl -X POST 'localhost:8000/api/notebooks/1/sources/upload?filename=notes.pdf' --data-binary @notes.pdf
curl -X POST localhost:8000/api/notebooks/1/chat -H 'content-type: application/json' \
  -d '{"question":"How do AVL trees stay balanced?"}'
```
