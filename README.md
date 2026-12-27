# Mini NotebookLM

Web app hỏi đáp trên tài liệu học tập (source-grounded Q&A), làm cho Project I.
Người dùng tạo notebook, thêm nguồn (dán text, TXT/MD/PDF/PPTX), rồi chat. Câu trả lời
có citation trỏ về đúng đoạn gốc (kèm số trang/slide nếu có).

- **Kế hoạch / tiến độ:** `PROJECT_PLAN.md`, `docs/project-roadmap.md`
- **Đánh giá chất lượng retrieval:** `reports/phase-6-eval.md` (BM25: Hit@1 = 93%, Hit@3 = 100% trên 28 câu)
- **Đợt cải thiện sau khi dùng thật (Gemini đọc PDF, rate limit, LaTeX):** `reports/phase-6-followup.md`
- **Kịch bản demo:** `docs/demo-checklist.md`

## Tính năng

- Tạo, đổi tên, xóa notebook.
- Thêm nguồn: dán text, upload `.txt` `.md` `.pdf` `.pptx` (PDF/PPTX giữ số trang/slide).
- Bật/tắt từng nguồn: nguồn tắt không được dùng khi chat.
- Chat có lưu lịch sử theo notebook, mỗi câu trả lời có citation `[1] [2]`.
- Bấm citation để xem đoạn gốc ở cột "Bằng chứng".
- LLM: `mock` (mặc định, chạy offline) hoặc `gemini`. Với Gemini:
  - PDF được Gemini đọc cả hình, đồ thị, công thức (không chỉ phần chữ), cắt mỗi phần 8 trang để
    không bị timeout; upload mất vài phút tùy độ dài và hạn mức của model.
  - Tài liệu nhỏ (dưới ~120 nghìn ký tự) được gửi nguyên cho Gemini, nên hỏi "bài này nói gì" cũng
    trả lời được; tài liệu lớn hơn thì chỉ gửi 3 đoạn liên quan nhất (RAG, tìm bằng BM25).
  - Câu trả lời trình bày theo dòng có thụt lề, công thức toán hiển thị bằng KaTeX.
  - Gặp giới hạn lượt gọi (429) thì tự chờ theo thời gian Gemini yêu cầu rồi thử lại.

## Cấu trúc

```
backend/app/
  main.py       API (FastAPI)
  db.py         SQLite: schema + kết nối
  ingest.py     đọc file -> cắt chunk -> lưu
  retrieval.py  tìm chunk liên quan (BM25)
  llm.py        sinh câu trả lời, đọc PDF bằng Gemini
backend/tests/  pytest
frontend/src/
  App.jsx       giao diện 3 cột
  api.js        hàm gọi backend
frontend/e2e/   Playwright E2E
demo_sources/   tài liệu mẫu để demo và đánh giá
eval/           bộ câu hỏi + script đo Hit@k
```

## Hướng dẫn chạy

Yêu cầu: Python 3.12, Node.js 22+, Docker (tùy chọn).

### Chạy local

```bash
# Cài đặt (lần đầu)
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cd frontend && npm install && cd ..

# Terminal 1: backend -> http://127.0.0.1:8000
./scripts/backend.sh

# Terminal 2: giao diện -> http://127.0.0.1:5173
cd frontend && npm run dev
```

### Chạy bằng Docker

```bash
cp .env.example .env
./scripts/docker-up.sh     # mở http://127.0.0.1:8080
./scripts/docker-down.sh   # tắt
```

### Dùng Gemini

Mặc định app chạy chế độ `mock` (không gọi AI). Muốn dùng Gemini thì sửa `.env`:

```
LLM_PROVIDER=gemini
GEMINI_API_KEY=<key lấy ở Google AI Studio>
GEMINI_MODEL=gemini-3.5-flash-lite   # bản free nhiều lượt nhất (500 lượt/ngày)
GEMINI_PDF_PARALLEL=3                # đọc 3 phần PDF cùng lúc, hợp với model 15 lượt/phút
```

```bash
./scripts/backend.sh     # local: script tự nạp .env
./scripts/docker-up.sh   # Docker: compose tự đọc .env
```
