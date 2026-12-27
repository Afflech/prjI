# Phase 6 — Báo cáo evaluation retrieval

Ngày: 2026-12-27 (hash embedding), cập nhật 2026-12-28 (BM25)
Chạy lại: `.venv/bin/python eval/run_eval.py` (offline, DB tạm, kết quả lặp lại được)

## 1. Thiết lập

**Tài liệu** (`demo_sources/`, 4 file, 24 chunk sau khi cắt):

| File | Định dạng | Nội dung | Trang/slide | Chunk |
|---|---|---|---|---|
| `cau-truc-du-lieu.md` | MD, tiếng Việt | mảng, DSLK, stack/queue, BST, AVL, bảng băm | — | 8 |
| `thuat-toan-sap-xep.txt` | TXT, tiếng Việt | 7 thuật toán sắp xếp, tính ổn định | — | 7 |
| `graph-algorithms.pdf` | PDF, tiếng Anh | BFS, DFS/topo sort, Dijkstra/Bellman-Ford, MST | 4 trang | 4 |
| `co-so-du-lieu.pptx` | PPTX, tiếng Việt | khóa, chuẩn hóa, ACID, chỉ mục, JOIN | 5 slide | 5 |

PDF/PPTX được sinh bởi `eval/make_demo_sources.py`. PDF viết tiếng Anh vì font chuẩn
Helvetica của PDF không có dấu tiếng Việt.

**Bộ câu hỏi** (`eval/questions.json`, 28 câu), mỗi câu ghi sẵn file nguồn, trang (nếu có) và
một cụm từ bằng chứng phải nằm trong chunk đúng:
- **keyword (20 câu):** câu hỏi dùng từ có trong tài liệu.
- **paraphrase (8 câu):** diễn đạt bằng từ khác/đồng nghĩa, để đo điểm yếu của cách so mặt chữ.

**Một citation đúng** khi: đúng file + đúng trang (nếu câu có trang) + chunk chứa cụm bằng chứng.

**Chỉ số:**
- Hit@1: tỉ lệ câu có citation đúng ở vị trí 1.
- Hit@3: tỉ lệ câu có citation đúng trong 3 citation trả về (UI hiển thị cả 3).
- MRR: trung bình của 1/vị trí đúng đầu tiên, không có thì tính 0.

## 2. Kết quả hiện tại: BM25 + stopword (2026-12-28)

| Nhóm | Số câu | Hit@1 | Hit@3 | MRR |
|---|---|---|---|---|
| keyword | 20 | **100%** | **100%** | **1.00** |
| paraphrase | 8 | 75% | **100%** | 0.85 |
| **tất cả** | 28 | **93%** | **100%** | **0.96** |

So với hash embedding (mục 3): Hit@1 71% → 93%, Hit@3 96% → 100%, MRR 0.82 → 0.96.

Chỉ còn 2 câu không đứng hạng 1, đều là paraphrase (từ khóa chung với từng chunk, in bằng `keywords()`):
- #23 "hợp với dãy gần như đã có thứ tự" (đúng ở hạng 2): chunk thắng chung 4 từ
  (hợp, thuật, thứ, tự), chunk đúng chỉ chung 3 (gần, hợp, thuật).
- #28 "dữ liệu có bị mất khi mất điện" (đúng ở hạng 3): "điện" không có trong tài liệu; còn lại
  "dữ liệu", "lưu", "mất" xuất hiện ở nhiều slide nên chunk về chỉ mục thắng.

Các câu trước đây sai vì từ phổ biến (#10, #12, #13: "does", "là", "gì"...) giờ đứng hạng 1 vì
stopword bị bỏ và IDF hạ điểm từ phổ biến. Câu paraphrase #21, #22, #27 lên hạng 1 nhờ các từ còn
chung với đáp án ("cân", "cây"; "chia"; "bảng", "nhanh"), nhưng #21 thắng rất sát (8.85 so với 8.78):
BM25 vẫn chỉ so mặt chữ, hỏi bằng từ hoàn toàn khác tài liệu thì vẫn trượt.

## 3. Kết quả cũ: hash embedding (2026-12-27, để so sánh)

| Nhóm | Số câu | Hit@1 | Hit@3 | MRR |
|---|---|---|---|---|
| keyword | 20 | 85% | **100%** | 0.93 |
| paraphrase | 8 | 38% | 88% | 0.54 |
| **tất cả** | 28 | 71% | **96%** | 0.82 |

Chi tiết từng câu (hash embedding):

| # | Loại | Câu hỏi | Kỳ vọng | Vị trí đúng | Top 1 trả về |
|---|---|---|---|---|---|
| 1 | keyword | Truy cập phần tử mảng theo chỉ số mất bao lâu? | cau-truc-du-lieu.md | 1 | cau-truc-du-lieu.md |
| 2 | keyword | Danh sách liên kết đôi khác gì danh sách liên kết thường? | cau-truc-du-lieu.md | 1 | cau-truc-du-lieu.md |
| 3 | keyword | Ngăn xếp hoạt động theo nguyên tắc nào? | cau-truc-du-lieu.md | 1 | cau-truc-du-lieu.md |
| 4 | keyword | Hàng đợi được dùng trong thuật toán nào? | cau-truc-du-lieu.md | 1 | cau-truc-du-lieu.md |
| 5 | keyword | Khi nào cây nhị phân tìm kiếm bị suy biến? | cau-truc-du-lieu.md | 1 | cau-truc-du-lieu.md |
| 6 | keyword | Cây AVL dùng phép xoay nào để khôi phục cân bằng? | cau-truc-du-lieu.md | 1 | cau-truc-du-lieu.md |
| 7 | keyword | Bảng băm xử lý va chạm như thế nào? | cau-truc-du-lieu.md | 1 | cau-truc-du-lieu.md |
| 8 | keyword | Sắp xếp nổi bọt có thể dừng sớm khi nào? | thuat-toan-sap-xep.txt | 1 | thuat-toan-sap-xep.txt |
| 9 | keyword | Sắp xếp trộn cần bao nhiêu bộ nhớ phụ? | thuat-toan-sap-xep.txt | 1 | thuat-toan-sap-xep.txt |
| 10 | keyword | Quick sort nên chọn chốt thế nào để tránh trường hợp xấu? | thuat-toan-sap-xep.txt | 2 | thuat-toan-sap-xep.txt |
| 11 | keyword | Độ phức tạp của sắp xếp đếm là bao nhiêu? | thuat-toan-sap-xep.txt | 1 | thuat-toan-sap-xep.txt |
| 12 | keyword | Thuật toán sắp xếp ổn định là gì? | thuat-toan-sap-xep.txt | 2 | thuat-toan-sap-xep.txt |
| 13 | keyword | How does BFS explore a graph? | graph-algorithms.pdf tr.1 | 2 | graph-algorithms.pdf tr.4 |
| 14 | keyword | What is a topological sort? | graph-algorithms.pdf tr.2 | 1 | graph-algorithms.pdf tr.2 |
| 15 | keyword | When does Dijkstra give wrong answers? | graph-algorithms.pdf tr.3 | 1 | graph-algorithms.pdf tr.3 |
| 16 | keyword | How does Kruskal algorithm build a minimum spanning tree? | graph-algorithms.pdf tr.4 | 1 | graph-algorithms.pdf tr.4 |
| 17 | keyword | Khóa ngoại dùng để làm gì? | co-so-du-lieu.pptx tr.1 | 1 | co-so-du-lieu.pptx tr.1 |
| 18 | keyword | Dạng chuẩn 3NF loại bỏ gì? | co-so-du-lieu.pptx tr.2 | 1 | co-so-du-lieu.pptx tr.2 |
| 19 | keyword | Tính nguyên tử của giao dịch nghĩa là gì? | co-so-du-lieu.pptx tr.3 | 1 | co-so-du-lieu.pptx tr.3 |
| 20 | keyword | LEFT JOIN trả về những dòng nào? | co-so-du-lieu.pptx tr.5 | 1 | co-so-du-lieu.pptx tr.5 |
| 21 | paraphrase | Cấu trúc nào giữ cây luôn cân đối sau khi thêm phần tử? | cau-truc-du-lieu.md | ✗ | cau-truc-du-lieu.md |
| 22 | paraphrase | Giải thuật nào chia đôi dãy rồi gộp lại? | thuat-toan-sap-xep.txt | 3 | thuat-toan-sap-xep.txt |
| 23 | paraphrase | Giải thuật nào hợp với dãy gần như đã có thứ tự? | thuat-toan-sap-xep.txt | 3 | thuat-toan-sap-xep.txt |
| 24 | paraphrase | Why is the shortest route wrong when a road has a negative cost? | graph-algorithms.pdf tr.3 | 1 | graph-algorithms.pdf tr.3 |
| 25 | paraphrase | Which method finds the cheapest tree that links every node? | graph-algorithms.pdf tr.4 | 1 | graph-algorithms.pdf tr.4 |
| 26 | paraphrase | What does depth-first traversal use besides recursion? | graph-algorithms.pdf tr.2 | 1 | graph-algorithms.pdf tr.2 |
| 27 | paraphrase | Làm sao để câu SELECT chạy nhanh hơn trên bảng lớn? | co-so-du-lieu.pptx tr.4 | 3 | co-so-du-lieu.pptx tr.1 |
| 28 | paraphrase | Dữ liệu đã lưu có bị mất khi mất điện không? | co-so-du-lieu.pptx tr.3 | 3 | cau-truc-du-lieu.md |

## 4. Phân tích lỗi của hash embedding (lý do chuyển sang BM25)

Đã in top 3 và các từ chung giữa câu hỏi và chunk cho mọi câu không đứng hạng 1. Có 4 nguyên nhân:

1. **Từ phổ biến được tính ngang từ khóa (không có IDF).**
   #13 "How **does** BFS explore a graph?": trang 4 thắng vì có "does not create" và "graph",
   trong khi trang 1 đúng chỉ thắng ở từ "bfs". Từ "explore" không khớp "explores" vì không
   có stemming (đưa về từ gốc).
2. **Đếm tần suất thô.** #28: chunk sai về bảng băm/mảng chỉ chung 2 từ ("khi", "mất") nhưng
   chữ "mất" lặp nhiều lần ("mất O(1)", "mất O(n)") nên điểm cao hơn chunk ACID đúng có 7 từ chung.
3. **Tiếng Việt bị tách theo âm tiết.** "phần tử", "cấu trúc", "trường hợp" thành các âm tiết
   rời xuất hiện khắp tài liệu. #21 và #10 đều bị kéo về các chunk nhiều âm tiết chung chung.
4. **Không hiểu nghĩa.** #21 hỏi "cân **đối**", tài liệu viết "cân **bằng**"; #22 "gộp" và "trộn";
   #27 "SELECT ... nhanh hơn" và "chỉ mục". Hash embedding (và cả BM25) chỉ so mặt chữ.

Tóm lại: nếu người dùng hỏi bằng từ có trong tài liệu thì luôn tìm ra (Hit@3 = 100%). Hỏi bằng
từ đồng nghĩa thì vẫn thường nằm trong top 3 nhưng hiếm khi đứng đầu.

## 5. Hướng cải thiện

| Cách | Sửa nguyên nhân | Trạng thái |
|---|---|---|
| Stopword + BM25 (IDF, TF bão hòa) | 1, 2 | **Đã làm 2026-12-28** (mục 2) |
| Tách từ tiếng Việt (ghép âm tiết thành từ) | 3 | Chưa: cần thư viện tách từ |
| Model embedding thật | 4, và hỏi chéo ngôn ngữ | Chưa: cần model/API, mất tính offline |

Chỉ sửa `retrieval.py` (và bỏ cột embedding trong DB); API và UI không đổi.

## 6. Kiểm tra tự động

`backend/tests/test_eval.py` chạy bộ eval trong pytest và yêu cầu Hit@3 keyword = 100%,
Hit@3 tổng ≥ 95%, Hit@1 tổng ≥ 85%, để sửa retrieval mà làm tệ đi thì test báo lỗi.

## 7. Giới hạn của chính phép đo

- Bộ câu hỏi nhỏ (28 câu) và do người viết tài liệu tự đặt, nên con số chỉ mang tính minh họa.
- 4 tài liệu khác chủ đề nhau nên chọn đúng **file** dễ; phần khó là chọn đúng **chunk**/trang.
- Chỉ đo retrieval, không đo chất lượng câu trả lời của LLM.
