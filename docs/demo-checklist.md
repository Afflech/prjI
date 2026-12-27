# Checklist demo

## Chuẩn bị (trước buổi demo)

- [ ] `.venv/bin/python -m pytest backend/tests` → tất cả pass.
- [ ] `.venv/bin/python eval/run_eval.py` → có bảng số liệu (để mở khi bị hỏi "chất lượng thế nào").
- [ ] Xóa DB cũ cho demo sạch: `rm -f backend/data/app.db`.
- [ ] Mở sẵn `demo_sources/` trong file manager để kéo file vào.
- [ ] Mở sẵn `reports/phase-6-eval.md` (và tài liệu ôn vấn đáp ở máy cá nhân).

## Chạy

**Cách 1 — Local (không cần mạng):**

```bash
./scripts/backend.sh          # terminal 1 → http://127.0.0.1:8000/health trả {"status":"ok"}
cd frontend && npm run dev    # terminal 2 → mở http://127.0.0.1:5173
```

**Cách 2 — Docker** (lần build đầu cần mạng để tải image):

```bash
cp .env.example .env
./scripts/docker-up.sh        # mở http://127.0.0.1:8080
docker compose ps             # backend và frontend phải "healthy"
./scripts/docker-down.sh      # tắt sau khi demo
```

## Kịch bản demo (~5 phút)

| Bước | Thao tác | Điểm cần nói |
|---|---|---|
| 1 | Tạo notebook "Ôn thi" | Mỗi notebook là một môn/chủ đề, có nguồn và lịch sử chat riêng |
| 2 | Upload `cau-truc-du-lieu.md`, `thuat-toan-sap-xep.txt`, `graph-algorithms.pdf`, `co-so-du-lieu.pptx` | Hỗ trợ 4 định dạng; file được cắt thành chunk 90 từ, gối 20 từ |
| 3 | Hỏi: "Cây AVL dùng phép xoay nào để khôi phục cân bằng?" | Câu trả lời có citation [1] [2] [3] |
| 4 | Bấm [1] | Cột phải hiện đoạn gốc → kiểm chứng được câu trả lời |
| 5 | Hỏi: "When does Dijkstra give wrong answers?" → bấm citation | Citation PDF có **số trang** (tr.3) |
| 6 | Hỏi: "Dạng chuẩn 3NF loại bỏ gì?" | Citation PPTX có **số slide** |
| 7 | Tắt nguồn `cau-truc-du-lieu.md`, hỏi lại câu bước 3 | Nguồn tắt không được dùng → không còn citation từ file đó |
| 8 | Bật lại nguồn, đổi tên notebook, F5 tải lại trang | Dữ liệu và lịch sử chat được lưu trong SQLite |
| 9 | Hỏi câu diễn đạt khác: "Cấu trúc nào giữ cây luôn cân đối?" | Chủ động nói hạn chế: hash embedding chỉ so mặt chữ (xem báo cáo eval) |
| 10 | Mở `reports/phase-6-eval.md` | Hit@3 = 96% (keyword 100%, paraphrase 88%) |

Nếu có Gemini key: chạy backend với `LLM_PROVIDER=gemini GEMINI_API_KEY=... ./scripts/backend.sh`
để câu trả lời là văn tự nhiên thay vì ghép đoạn trích.

## Sự cố thường gặp

| Hiện tượng | Nguyên nhân / cách xử lý |
|---|---|
| UI báo lỗi mạng khi tạo notebook | Backend chưa chạy hoặc khác port 8000 |
| Upload PDF báo "không có text" | PDF scan (chỉ có ảnh), app không hỗ trợ OCR |
| Chat báo lỗi 502 | Đang chọn `LLM_PROVIDER=gemini` mà thiếu key hoặc mất mạng |
| Lỗi SQL lạ sau khi pull code mới | DB tạo từ schema cũ → xóa `backend/data/app.db` |

## Việc tồn đọng trước release

- [x] Playwright E2E: 2 passed (2026-12-27).
- [x] Docker stack healthy, UI qua :8080 hoạt động (2026-12-27).
- [x] Gemini thật chạy được với `gemini-3.6-flash` (2026-12-27).
- [ ] (Tùy chọn) Cải thiện retrieval bằng stopword/IDF, đo lại bằng `eval/run_eval.py`.
