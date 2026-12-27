# Checklist demo

## Chuẩn bị (trước buổi demo)

- [ ] `.venv/bin/python -m pytest backend/tests` → tất cả pass.
- [ ] `.venv/bin/python eval/run_eval.py` → có bảng số liệu (để mở khi bị hỏi "chất lượng thế nào").
- [ ] (Tùy chọn) Xóa DB cho demo sạch: `rm -f backend/data/app.db`. DB cũ không cần xóa, app tự nâng cấp.
- [ ] Nếu demo bằng Gemini: kiểm tra hạn mức trong AI Studio (RPD còn đủ), và **upload sẵn** slide bài giảng
      trước buổi demo (mỗi 8 trang tốn 1 lượt, đọc một lần là lưu luôn).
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
| 9 | Hỏi câu diễn đạt khác: "Cấu trúc nào giữ cây luôn cân đối?" | Vẫn tìm đúng nhờ BM25; chủ động nói hạn chế: chỉ so mặt chữ, không hiểu đồng nghĩa / hỏi chéo ngôn ngữ |
| 10 | Mở `reports/phase-6-eval.md` | BM25: Hit@1 93%, Hit@3 100% (hash embedding cũ: 71% / 96%) |

### Phần Gemini (nếu có key; `.env`: `LLM_PROVIDER=gemini`, model Flash Lite, `GEMINI_PDF_PARALLEL=3`)

| Bước | Thao tác | Điểm cần nói |
|---|---|---|
| 11 | Mở notebook có slide bài giảng đã upload sẵn (vd `Lec09.2-DCT.pdf`) | Gemini đã đọc cả hình, công thức lúc upload; `pypdf` chỉ lấy được ~9 nghìn ký tự của 54 trang |
| 12 | Hỏi: "lecture này nói về gì?" | Tài liệu nhỏ → gửi nguyên tài liệu (long context), câu hỏi tổng quát vẫn trả lời được |
| 13 | Hỏi: "eye diagram là gì?" → bấm citation | Citation trỏ đúng trang có hình; phần ngoài tài liệu được ghi là kiến thức bổ sung |
| 14 | Hỏi một câu có công thức (vd xác suất lỗi của m-PAM) | Công thức hiện bằng KaTeX; câu trả lời có thụt lề |
| 15 | Nói về hạn mức free | RPM/TPM/RPD; 429 thì tự chờ theo `retryDelay`; hết lượt ngày thì báo rõ |

## Sự cố thường gặp

| Hiện tượng | Nguyên nhân / cách xử lý |
|---|---|
| UI báo lỗi mạng khi tạo notebook | Backend chưa chạy hoặc khác port 8000 |
| Upload PDF báo "không có text" | PDF scan (chỉ có ảnh) khi chạy `mock`; dùng Gemini thì đọc được |
| Chat báo lỗi 502 | Đang chọn `LLM_PROVIDER=gemini` mà thiếu key hoặc mất mạng; đọc lý do trong thông báo |
| "hết lượt gọi miễn phí trong ngày" | Hết RPD của model → đổi `GEMINI_MODEL` (vd Flash Lite) hoặc chờ sang ngày |
| "vượt giới hạn lượt gọi" (429) sau 3 lần thử | Giảm `GEMINI_PDF_PARALLEL`, chờ một phút rồi thử lại |
| "sai tên model (mã 404)" | Sửa `GEMINI_MODEL` theo mã model trong AI Studio |
| Upload PDF báo "quá thời gian chờ" | Gemini quá tải; thử lại (mỗi phần 8 trang, timeout 180 giây) |
| Câu trả lời vẫn chỉ ghép đoạn trích | Backend đang chạy `mock`: kiểm tra `LLM_PROVIDER` trong `.env`, chạy lại `./scripts/backend.sh` |

## Việc tồn đọng trước release

- [x] Playwright E2E: 2 passed (2026-12-27).
- [x] Docker stack healthy, UI qua :8080 hoạt động (2026-12-27).
- [x] Gemini thật chạy được với `gemini-3.6-flash` (2026-12-27).
- [x] Gemini 3.5 Flash Lite đọc slide 54 trang và trả lời câu tổng quan (2026-12-28, user tự chạy).
- [ ] Build lại Docker sau đợt cải thiện 2026-12-28 (có thêm KaTeX, cần mạng).
- [ ] (Tùy chọn) Cải thiện retrieval bằng stopword/IDF, đo lại bằng `eval/run_eval.py`.
