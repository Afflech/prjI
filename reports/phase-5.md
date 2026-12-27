# Phase 5 — Docker và Gemini (kèm E2E còn sót của Phase 4)

Ngày: 2026-12-27

## Playwright E2E (Phase 4)

- Cài Chromium headless shell: `npx playwright install chromium`.
- `cd frontend && npm run test:e2e` → **2 passed**:
  - dán nguồn → chat → citation → evidence → tắt nguồn → không còn citation;
  - upload Markdown → hỏi → có citation.
- Sửa test: bước tắt nguồn dùng `click()` thay cho `uncheck()`. Checkbox là controlled
  component, chỉ đổi trạng thái sau khi API trả về, nên `uncheck()` (đòi đổi ngay) báo lỗi
  dù app đúng.

## Docker (mock provider)

Chạy: `LLM_PROVIDER=mock ./scripts/docker-up.sh` (đặt biến trên lệnh để ghi đè `.env`).

| Kiểm tra | Kết quả |
|---|---|
| Build image backend + frontend | OK |
| `docker compose ps` | backend `healthy`, frontend `healthy` |
| `GET :8000/health` (backend trực tiếp) | 200 `{"status":"ok"}` |
| `GET :8080/health` (qua nginx) | 200 |
| `GET :8080/` | 200, trả `index.html` của bản build |
| API qua nginx: tạo notebook, upload PDF + PPTX, chat, xóa | 201 / 201 / 200 / 204; citation đầu = `graph-algorithms.pdf` trang 3 |
| Trình duyệt Chromium trên `:8080`: tạo notebook → upload PPTX → hỏi → bấm citation → xóa | OK, evidence hiện đúng slide 2 |
| Log container có chuỗi `key=` | 0 dòng |

Tắt: `./scripts/docker-down.sh` (volume `backend_data` được giữ).

## Gemini

- Unit test: thiếu key → HTTP 502 và không lưu tin nhắn; parse response; key gửi qua header
  `x-goog-api-key`, không nằm trong URL. Pass.
- **Gọi API thật (user tự chạy, key nạp từ `.env`, không in ra):**
  - `GEMINI_MODEL=gemini-2.0-flash` (giá trị cũ trong `.env`) → **404**: model không còn trong
    danh sách model của key (đã kiểm tra bằng `GET /v1beta/models`).
  - `GEMINI_MODEL=gemini-2.5-flash` → OK: "Dựa trên các tài liệu được cung cấp, cây AVL cân bằng
    bằng cách thực hiện các thao tác xoay (rotate) [1]."
  - Qua API chat thật (upload `graph-algorithms.pdf`, hỏi "Khi nào Dijkstra cho kết quả sai?")
    với `gemini-3.6-flash` → HTTP 200, citation trang 3. Model mặc định giữ `gemini-3.6-flash`
    (lần kiểm tra danh sách model trước ra 0 là do zsh làm hỏng lệnh curl, không phải model không có).

## Bug tìm được nhờ test Gemini thật

Gemini trả lời "không tìm thấy" dù trang 3 có câu "Dijkstra gives wrong answers when some edges
have negative weight". Nguyên nhân: prompt chỉ chứa `quote`, mà `quote` bị cắt 240 ký tự đầu của
chunk, nên câu nằm cuối chunk không tới được LLM. Mock LLM không lộ lỗi này vì chỉ ghép đoạn trích.

Sửa: `quote` = trọn chunk (tối đa 90 từ); mock answer tự cắt 200 ký tự cho dễ đọc.
Test hồi quy: `test_llm_prompt_gets_whole_chunk`.

## Thử lại khi Gemini quá tải

Một lần gọi bị Gemini trả **503** (server quá tải); app trả 502 đúng thiết kế nhưng người dùng thấy lỗi.
Thêm `send_with_retry()` trong `llm.py`:
- 429/503 (lỗi tạm thời) → chờ 2s, rồi 4s, thử tối đa 3 lần;
- lỗi khác (400/403 sai key, 404 sai model) → báo lỗi ngay, thử lại vô ích;
- quá 60s không trả lời (`TimeoutError`) → 502 thay vì 500 (trước đây timeout 30s và lỗi này không được bắt).

Kiểm tra với Gemini thật (`gemini-3.6-flash`, câu "Khi nào Dijkstra cho kết quả sai?"):

| Lần | Thử lại | Thời gian | Kết quả |
|---|---|---|---|
| 1 (trước khi sửa prompt) | — | — | 503 → HTTP 502 |
| 2 | 0 | 24.9s | 200: "...khi một số cạnh trong đồ thị có trọng số âm [1]", trang 3 |
| 3 | **2 (chờ 2s, 4s)** | 30.0s | 200, cùng câu trả lời → retry hoạt động thật |
| 4 | 0 | 13.4s | 200, cùng câu trả lời |

Unit test: `test_gemini_retries_on_503_then_succeeds`, `test_gemini_gives_up_after_3_attempts`,
`test_gemini_does_not_retry_404`, `test_gemini_timeout_becomes_runtime_error`.

## Làm Gemini bền hơn (2026-12-28)

Đã thử thêm Groq làm provider dự phòng (tài liệu Groq: free khoảng 10 request/phút, 100 request/ngày),
nhưng **đã gỡ ra** vì user không tạo được tài khoản Groq. Giữ lại các sửa lỗi cho Gemini:
- lỗi 500 cũng được thử lại (cùng 429, 503);
- `ERROR_MESSAGES` dịch mã lỗi sang tiếng Việt (404 → "sai tên model", 429 → "vượt giới hạn lượt gọi"...);
- câu trả lời rỗng → lỗi 502 (trước đây: lưu tin nhắn trống vào lịch sử);
- dữ liệu không phải JSON → lỗi 502 (trước đây: lỗi 500).

Kiểm tra với bản code cuối (đã gỡ Groq):
- unit test 28 passed;
- Gemini thật: HTTP 200 (5,4s), "Thuật toán Dijkstra cho kết quả sai khi đồ thị có một số cạnh mang
  trọng số âm (negative weight) [1]", citation trang 3;
- `GEMINI_MODEL=khong-ton-tai` → HTTP 502 (0,2s): "Gemini: sai tên model (mã 404, 1 lần thử)".

## Kết luận

Phase 4: Done (đã có E2E chạy pass). Phase 5: Done (Docker + Gemini thật).
