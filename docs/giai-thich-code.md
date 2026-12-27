# Giải thích code — ôn vấn đáp

## 1. Bức tranh tổng thể

```
Trình duyệt (React)  ──HTTP/JSON──>  FastAPI (main.py)  ──SQL──>  SQLite (db.py)
                                        │
                                        ├─ ingest.py     đọc file, cắt chunk, lưu
                                        ├─ retrieval.py  embedding + tìm chunk liên quan
                                        └─ llm.py        sinh câu trả lời (mock / Gemini)
```

Ý tưởng chính là **RAG (Retrieval-Augmented Generation)**: không bắt AI "nhớ" tài liệu, mà
mỗi lần hỏi thì **tìm** các đoạn liên quan trước, rồi đưa các đoạn đó cho AI trả lời.
Mỗi đoạn được dùng trở thành một **citation** để người dùng kiểm chứng.

| File | Số dòng | Vai trò |
|---|---|---|
| `backend/app/main.py` | ~200 | Khai báo tất cả API, kiểm tra input, gọi các module khác |
| `backend/app/db.py` | ~75 | Schema 4 bảng, mở kết nối, đổi row -> dict |
| `backend/app/ingest.py` | ~95 | Đọc TXT/MD/PDF/PPTX, cắt chunk, lưu source + chunk |
| `backend/app/retrieval.py` | ~85 | Tách từ, hash embedding, cosine, tìm top 3 |
| `backend/app/llm.py` | ~75 | Mock answer hoặc gọi Gemini |
| `frontend/src/api.js` | ~20 | Hàm `api()` gọi backend, ném lỗi nếu status không OK |
| `frontend/src/App.jsx` | ~250 | Toàn bộ giao diện 3 cột + state |

## 2. Database (db.py)

```
notebooks 1──n sources 1──n chunks
notebooks 1──n messages
```

- `sources.enabled`: 1 = được dùng khi chat, 0 = bỏ qua.
- `chunks.page`: số trang PDF / số slide PPTX, `NULL` với TXT/MD/text dán.
- `chunks.embedding`: vector lưu dạng chuỗi JSON (SQLite không có kiểu mảng).
- `messages.citations`: danh sách citation dạng JSON, để mở lại lịch sử vẫn bấm được trích dẫn.
- `ON DELETE CASCADE`: xóa notebook thì sources/chunks/messages tự xóa theo.
  **Phải** có `PRAGMA foreign_keys = ON`, vì SQLite mặc định tắt khóa ngoại.

## 3. Ba luồng chính

### Luồng A — Thêm nguồn

1. UI: `uploadFile()` gửi `POST /api/notebooks/{id}/sources/upload?filename=x.pdf`, body là
   nguyên nội dung file (hoặc `addText()` gửi JSON `{title, content}`).
2. `main.upload_source()`: kiểm tra notebook tồn tại, đuôi file (`file_type`), file rỗng, quá 10 MB.
3. `ingest.extract_pages()`: lấy text → list `(số trang, text)`.
4. `ingest.save_source()`: trong **một transaction**:
   insert source → với mỗi trang: `chunk_text()` → với mỗi chunk: `embed()` → insert chunk.

### Luồng B — Chat

1. UI: `sendQuestion()` gửi `POST /api/notebooks/{id}/chat` với `{question}`.
2. `retrieval.search()`:
   - lấy mọi chunk thuộc các source **đang bật** của notebook (JOIN + `enabled = 1`);
   - bỏ chunk không có từ nào chung với câu hỏi;
   - tính `cosine(vector câu hỏi, vector chunk)`, sắp xếp giảm dần, lấy 3 chunk đầu → citations.
3. `llm.generate_answer()`: không có citation thì trả "Không tìm thấy..."; có thì mock/Gemini trả lời.
4. Lưu tin nhắn user + assistant (kèm citations) trong một transaction, trả `{answer, citations}`.
5. UI tải lại `GET /messages` để hiện lịch sử.

### Luồng C — Xem bằng chứng

Bấm chip `[1]` → `openCitation()` → `GET /api/chunks/{chunk_id}` → cột phải hiện toàn văn chunk,
tên source, số trang.

## 4. Các hàm quan trọng, viết tay được

### `chunk_text(text)` — cắt đoạn có gối đầu

```python
words = text.split()
if not words: return []
step = 90 - 20                                   # 70
starts = range(0, max(len(words) - 20, 1), step) # 0, 70, 140, ...
return [" ".join(words[s : s + 90]) for s in starts]
```
- Vì sao `len(words) - 20`? Chunk cuối luôn bắt đầu trước 20 từ cuối, nên không tạo ra
  một chunk thừa chỉ toàn từ đã có ở chunk trước.
- `max(..., 1)`: text ngắn hơn 20 từ thì vẫn ra 1 chunk.

### `embed(text)` — hash embedding

```python
vector = [0.0] * 256
for token in tokenize(text):
    vector[zlib.crc32(token.encode()) % 256] += 1
length = sqrt(sum(x*x for x in vector))
return [x / length for x in vector] if length else vector
```

### `cosine(a, b)`

`cos(a, b) = a·b / (|a|·|b|)`. Vì `embed` đã chia cho độ dài nên |a| = |b| = 1, chỉ còn tích
vô hướng: `sum(x*y for x, y in zip(a, b))`.

### `tokenize(text)`

`NFC` (chuẩn hóa dấu tiếng Việt) → `casefold` (chữ thường) → regex `[^\W_]+` (chuỗi chữ/số
Unicode liên tiếp). Ví dụ `"Đồ THỊ, có đỉnh!"` → `["đồ", "thị", "có", "đỉnh"]`.

## 5. Câu hỏi "oái oăm" thường gặp

**Bỏ phần overlap trong chunk_text thì sao?**
Câu nằm vắt qua ranh giới 2 chunk sẽ bị cắt đôi, không chunk nào chứa đủ ý → khó tìm.

**Sao không dùng `hash()` của Python mà dùng `crc32`?**
`hash()` của chuỗi được ngẫu nhiên hóa mỗi lần chạy chương trình (PYTHONHASHSEED). Restart
server thì vector câu hỏi mới sẽ không khớp với vector cũ trong DB. `crc32` luôn ra cùng kết quả.

**Bỏ bước lọc "phải có từ chung" trong search thì sao?**
256 ô mà có hàng nghìn từ → hai từ khác nhau có thể rơi vào cùng ô (va chạm hash), làm cosine > 0
dù chẳng liên quan. Bước lọc loại các kết quả "ăn may" này. (Test: `test_unrelated_question_has_no_citation`.)

**Bỏ bước chuẩn hóa vector thì sao?**
Chunk dài có nhiều từ → vector "to" hơn → điểm cao hơn chỉ vì dài. Chuẩn hóa để so sánh công bằng,
và để cosine = tích vô hướng.

**Bỏ `with db:` thì sao?**
Python sqlite3 không tự commit → dữ liệu không được lưu. Còn nếu commit thủ công từng câu lệnh mà
lỗi ở giữa (ví dụ embed lỗi ở chunk thứ 5), sẽ còn lại một source thiếu chunk. `with db:` gom thành
một transaction: thành công thì commit, lỗi thì rollback. (Test: `test_save_source_rolls_back_on_error`.)

**Bỏ `PRAGMA foreign_keys = ON` thì sao?**
Xóa notebook nhưng chunks/messages vẫn còn rác trong DB. (Test: `test_foreign_keys_cascade`.)

**`f"SELECT * FROM {table}"` có bị SQL injection không?**
Không, vì `table` chỉ là hằng số viết trong code ("notebooks", "sources"), không lấy từ người dùng.
Giá trị do người dùng gửi lên (`id`, `title`...) luôn đi qua tham số `?`.

**Vì sao lỗi Gemini trả 502 chứ không phải 500?**
502 Bad Gateway nghĩa là server của mình chạy đúng, nhưng dịch vụ phía sau (Gemini) lỗi. Và nếu đã
chọn Gemini mà thiếu key thì báo lỗi luôn, không âm thầm dùng mock, tránh người dùng tưởng đó là
câu trả lời của AI.

**Vì sao gửi API key qua header `x-goog-api-key` chứ không để trong URL?**
URL hay bị ghi vào log/proxy, nên để key trong URL dễ lộ.

**Vì sao upload gửi raw body chứ không dùng form multipart?**
FastAPI cần cài thêm `python-multipart` mới đọc được form. Gửi thẳng bytes của file thì chỉ cần
`await request.body()`, ít phụ thuộc hơn, còn tên file đi qua `?filename=`.

**Pydantic làm gì ở đây?**
Kiểm tra input tự động: `title` rỗng hoặc dài quá thì trả 422, không cần tự viết `if`.
`str_strip_whitespace=True` tự cắt khoảng trắng hai đầu, nên `"   "` bị coi là rỗng.

**`Depends(get_db)` là gì?**
Dependency injection của FastAPI: trước mỗi request mở kết nối DB, truyền vào hàm, sau request
thì chạy phần `finally` để đóng kết nối.

**`lifespan` để làm gì?**
Chạy `init_db()` đúng một lần khi server khởi động, để tạo bảng nếu chưa có.

**Mock LLM là gì, sao cần?**
Ghép 2 đoạn trích tốt nhất thành câu trả lời. Nhờ vậy demo và test chạy offline, không cần API key,
và kết quả luôn giống nhau nên test được.

**PPTX/PDF lấy số trang thế nào?**
`enumerate(pages, start=1)` đánh số từ 1, bỏ trang rỗng. PDF scan (chỉ có ảnh) không có text
nên báo lỗi 400.

**Frontend: `useEffect(..., [notebookId])` làm gì?**
Mỗi khi đổi notebook đang chọn thì tải lại nguồn và lịch sử chat của notebook đó.

**Frontend: hàm `run()` làm gì?**
Bọc mọi lời gọi API: bật `busy` để khóa nút (tránh bấm 2 lần), bắt lỗi để hiện thông báo, xong thì tắt `busy`.

## 6. Hạn chế (nên chủ động nói)

- Hash embedding chỉ so **từ giống nhau**, không hiểu **nghĩa** ("ô tô" khác "xe hơi").
  Muốn tốt hơn thì thay `embed()` bằng model embedding thật; phần còn lại giữ nguyên.
- `search` duyệt toàn bộ chunk (O(n)); dữ liệu lớn thì cần vector index (FAISS...).
- Không có đăng nhập; chưa hỗ trợ DOCX, URL, PDF scan (OCR).

## 7. Chạy và kiểm tra

```bash
./scripts/backend.sh                       # backend :8000
cd frontend && npm run dev                 # giao diện :5173
.venv/bin/python -m pytest backend/tests   # 18 test
```
