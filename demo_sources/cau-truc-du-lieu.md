# Cấu trúc dữ liệu cơ bản

## Mảng

Mảng lưu các phần tử liên tiếp nhau trong bộ nhớ. Nhờ đó truy cập phần tử theo chỉ số
mất thời gian O(1). Nhược điểm của mảng là chèn hoặc xóa ở giữa phải dịch chuyển các
phần tử phía sau, tốn O(n). Mảng động như list trong Python tự cấp phát lại vùng nhớ lớn
gấp đôi khi đầy, nên thao tác thêm vào cuối có chi phí khấu hao O(1).

## Danh sách liên kết

Danh sách liên kết gồm các nút, mỗi nút chứa dữ liệu và con trỏ tới nút kế tiếp. Chèn
hoặc xóa một nút khi đã biết vị trí chỉ mất O(1) vì chỉ cần đổi con trỏ. Tuy nhiên muốn
tìm phần tử thứ k phải duyệt từ đầu danh sách, mất O(n). Danh sách liên kết đôi có thêm
con trỏ tới nút phía trước để duyệt được theo hai chiều.

## Ngăn xếp và hàng đợi

Ngăn xếp (stack) hoạt động theo nguyên tắc LIFO: phần tử vào sau thì ra trước, với hai
thao tác push và pop. Ngăn xếp được dùng để quản lý lời gọi hàm đệ quy, kiểm tra dấu
ngoặc cân bằng và tính giá trị biểu thức hậu tố. Hàng đợi (queue) hoạt động theo nguyên
tắc FIFO: phần tử vào trước thì ra trước, với hai thao tác enqueue và dequeue. Hàng đợi
được dùng trong thuật toán BFS và trong lập lịch tiến trình.

## Cây nhị phân tìm kiếm

Cây nhị phân tìm kiếm (BST) là cây nhị phân mà mọi khóa ở cây con trái nhỏ hơn khóa
của nút gốc, còn mọi khóa ở cây con phải lớn hơn khóa của nút gốc. Tìm kiếm, chèn và
xóa mất thời gian tỉ lệ với chiều cao của cây. Nếu chèn các khóa đã sắp xếp tăng dần,
cây bị suy biến thành danh sách và chiều cao trở thành n. Duyệt trung thứ tự (inorder)
một cây nhị phân tìm kiếm cho ra các khóa theo thứ tự tăng dần.

## Cây AVL

Cây AVL là cây nhị phân tìm kiếm tự cân bằng. Tại mọi nút, chiều cao của cây con trái
và cây con phải chênh lệch nhau không quá 1. Sau mỗi lần chèn hoặc xóa, nếu hệ số cân
bằng bị vi phạm thì cây thực hiện phép xoay đơn (xoay trái, xoay phải) hoặc phép xoay
kép (trái-phải, phải-trái) để khôi phục cân bằng. Nhờ vậy chiều cao luôn là O(log n) và
mọi thao tác tìm kiếm, chèn, xóa đều mất O(log n).

## Bảng băm

Bảng băm dùng hàm băm để biến khóa thành chỉ số trong một mảng các ô. Khi hai khóa khác
nhau cho cùng một chỉ số thì xảy ra va chạm. Có hai cách xử lý va chạm phổ biến: nối
chuỗi (mỗi ô giữ một danh sách các phần tử) và địa chỉ mở (tìm ô trống khác theo dò
tuyến tính hoặc dò bậc hai). Với hàm băm tốt và hệ số tải thấp, tra cứu trung bình mất
O(1). Khi hệ số tải vượt ngưỡng, bảng được mở rộng và băm lại toàn bộ phần tử.
