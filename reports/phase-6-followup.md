# Phase 6 (tiếp) — Rà soát sau khi dùng thật: Gemini đọc PDF, rate limit, LaTeX

Ngày: 2026-12-28

## 1. Bối cảnh

Sau khi Phase 6 xong, app được thử với slide bài giảng thật (`Lec09.2-DCT.pdf`, môn Nhập môn
Kỹ thuật Truyền thông: 54 trang, 151 ảnh). Kết quả kém:

| Hiện tượng | Nguyên nhân tìm ra |
|---|---|
| Câu trả lời chỉ là đoạn trích ghép lại, cắt cụt giữa chừng | Backend chạy local đang dùng `mock`: `scripts/backend.sh` không đọc `.env` (chỉ Docker tự đọc) |
| 3 citation gần như ngẫu nhiên | Hash embedding tính từ phổ biến ("the") ngang từ khóa |
| "lecture này làm gì", "eye diagram là gì" không trả lời được | RAG chỉ gửi 3 đoạn; và `pypdf` chỉ lấy được ~9.000 ký tự chữ, nội dung slide nằm trong hình |
| Upload PDF qua Gemini: timeout, rồi 429 | Gửi cả 54 trang một lần; sau đó gọi song song vượt giới hạn free (Gemini 3.6 Flash: 5 lượt/phút, 20 lượt/ngày) |
| Câu trả lời khó đọc | Dồn thành một khối, lẫn ký hiệu Markdown/LaTeX thô, 48 nút citation, có lời chào thừa |

## 2. Các thay đổi

### 2.1 Chạy local
- `scripts/backend.sh` tự nạp `.env` nếu có (giống docker compose); biến đặt trên dòng lệnh được ưu tiên;
  bỏ ngoặc kép/đơn và `\r` như compose. Test/E2E vẫn ép `LLM_PROVIDER=mock`.

### 2.2 Retrieval: hash embedding → BM25
- `retrieval.py`: `keywords()` (bỏ stopword Anh/Việt, kể cả tiếng Việt không dấu) + `bm25_scores()`
  (IDF, K1 = 1.5, B = 0.75). Bỏ `embed()`/`cosine()`.
- Eval 28 câu: Hit@1 71% → **93%**, Hit@3 96% → **100%**, MRR 0.82 → **0.96** (chi tiết `reports/phase-6-eval.md`).

### 2.3 Database
- Bỏ cột `chunks.embedding`. `SCHEMA_VERSION = 2` lưu trong `PRAGMA user_version`.
- DB cũ được **tự nâng cấp** (`ALTER TABLE chunks DROP COLUMN embedding`), giữ nguyên notebook, nguồn,
  lịch sử chat. (Bản đầu tiên chỉ báo lỗi và bắt xóa DB; đổi theo góp ý của user.)

### 2.4 Gần NotebookLM hơn
- **Gemini đọc PDF lúc upload** (`llm.gemini_read_pdf`): gửi PDF inline, Gemini chép chữ, viết công thức,
  mô tả hình từng trang, trả JSON `[{page, text}]`. Chỉ khi `LLM_PROVIDER=gemini`; mock vẫn dùng `pypdf`.
- **Long context**: Gemini + tài liệu đang bật ≤ 120.000 ký tự → gửi nguyên tài liệu thay vì 3 đoạn.
  `keep_cited()` chỉ giữ đoạn được model nhắc tới và đánh số lại `[1]`, `[2]`...
- Upload chạy trong `run_in_threadpool` để không chặn event loop; nginx `proxy_read_timeout 900s`;
  giao diện hiện "Đang đọc file...".

### 2.5 Vừa với rate limit bản free
- PDF được cắt mỗi phần 8 trang (`ingest.split_pdf`) → hết timeout khi đọc file dài.
- `GEMINI_PDF_PARALLEL` (mặc định 1 = đọc lần lượt): số phần gửi cùng lúc, đặt theo lượt/phút của model.
- `send_with_retry`: khi 429, chờ đúng `retryDelay` Gemini gửi kèm (tối đa 65 giây) thay vì 2s/4s cố định;
  429 hết lượt trong ngày (`PerDay`) thì báo ngay, không thử lại.
- Khuyến nghị cấu hình free: `GEMINI_MODEL` = Gemini 3.5 Flash Lite (15 lượt/phút, 500 lượt/ngày),
  `GEMINI_PDF_PARALLEL=3`. Upload 54 trang = 7 lượt; mỗi câu hỏi = 1 lượt.

### 2.6 Trình bày câu trả lời
- Prompt: văn bản thuần, không Markdown, mỗi ý một dòng, ý con thụt lề, không lời chào, mỗi ý 1–2 nguồn;
  kiến thức ngoài tài liệu phải ghi rõ là bổ sung. Backend bỏ `**` nếu còn sót.
- Frontend `AnswerText`: hiện theo dòng, thụt lề treo cho danh sách.
- Công thức: Gemini viết LaTeX trong `$...$` / `$$...$$`; `MathText` vẽ bằng **KaTeX** (dependency mới duy
  nhất của frontend). LaTeX sai hiện chữ đỏ, không làm hỏng trang.

### 2.7 Dọn repo
- README rút gọn phần chạy (chỉ còn lệnh); bỏ mục test/sự cố/ví dụ API.
- Tài liệu ôn vấn đáp giữ ở máy cá nhân (`.gitignore`), cùng `.vscode/`.
- Bỏ biến thừa `EMBEDDING_PROVIDER`; E2E ép `LLM_PROVIDER=mock`; `<html lang="vi">`.

## 3. Kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| `pytest backend/tests` | **42 passed** (thêm test BM25, migration, long context, keep_cited, đọc PDF giả lập, cắt PDF giữ số trang, đọc song song, retryDelay, hết lượt ngày, định dạng/LaTeX trong prompt) |
| `npm run test:e2e` | 2 passed |
| `npm run build` | OK |
| `eval/run_eval.py` | Hit@1 93%, Hit@3 100%, MRR 0.96 |
| `docker compose config --quiet` | OK |
| Gemini thật (user tự chạy, Gemini 3.5 Flash Lite) | Upload `Lec09.2-DCT.pdf` thành công; hỏi tổng quan bài giảng và "eye diagram là gì" trả lời đúng, citation đúng trang |
| Hiển thị theo dòng + KaTeX | Kiểm tra bằng ảnh chụp với câu trả lời mẫu (Playwright) |

Chưa kiểm tra lại: Docker runtime sau đợt này (cần mạng để build lại, có thêm KaTeX); định dạng mới
và LaTeX với câu trả lời Gemini thật (user mới xác nhận phần thụt lề).

## 4. Giới hạn còn lại

- BM25 chỉ so mặt chữ: không hiểu đồng nghĩa, không hỏi chéo ngôn ngữ khi tài liệu lớn (đi đường RAG).
- Gemini đọc PDF có thể chép sai/bỏ sót; mỗi upload tốn lượt free (8 trang = 1 lượt).
- Bản free: 3.6 Flash chỉ 20 lượt/ngày; Flash Lite 500 lượt/ngày nhưng trả lời kém hơn một chút.
- Nguồn upload trước đợt này phải upload lại để được Gemini đọc.
- Eval chỉ đo retrieval (BM25), chưa đo chất lượng câu trả lời của Gemini.
