"""Sinh 2 file demo nhị phân: demo_sources/graph-algorithms.pdf và demo_sources/co-so-du-lieu.pptx.

Chạy:  .venv/bin/python eval/make_demo_sources.py
Nội dung viết sẵn ở dưới nên chạy lại bao nhiêu lần cũng ra cùng nội dung.
PDF viết tiếng Anh vì font chuẩn Helvetica của PDF không có dấu tiếng Việt.
"""

import textwrap
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "demo_sources"

# Mỗi phần tử là một trang PDF
PDF_PAGES = [
    "Graph algorithms. Breadth first search (BFS) explores a graph level by level using a queue. "
    "Starting from a source vertex it visits all neighbors first, then the neighbors of those neighbors. "
    "In an unweighted graph BFS finds the shortest path, measured in number of edges, from the source "
    "to every reachable vertex. With an adjacency list BFS runs in O(V + E) time.",

    "Depth first search (DFS) goes as deep as possible along each branch before backtracking. "
    "It can be implemented with recursion or with an explicit stack. DFS is used to detect cycles, "
    "to find connected components and to produce a topological order. A topological sort of a directed "
    "acyclic graph lists the vertices so that every edge goes from an earlier vertex to a later one, "
    "which is useful for scheduling tasks with dependencies.",

    "Dijkstra algorithm computes single source shortest paths in a graph with non negative edge weights. "
    "It repeatedly picks the unvisited vertex with the smallest tentative distance from a priority queue "
    "and relaxes its outgoing edges. With a binary heap it runs in O((V + E) log V). Dijkstra gives wrong "
    "answers when some edges have negative weight. Bellman-Ford handles negative weights by relaxing every "
    "edge V - 1 times and can also detect a negative cycle.",

    "A minimum spanning tree connects all vertices of a weighted undirected graph with the smallest total "
    "edge weight. Kruskal algorithm sorts the edges by weight and adds an edge whenever it does not create "
    "a cycle, using a disjoint set union structure to check this quickly. Prim algorithm grows the tree "
    "from one vertex and always adds the cheapest edge that connects the tree to a new vertex.",
]

# Mỗi phần tử là (tiêu đề, nội dung) của một slide
PPTX_SLIDES = [
    ("Khóa chính và khóa ngoại",
     "Khóa chính xác định duy nhất mỗi bản ghi trong bảng và không được mang giá trị NULL. "
     "Khóa ngoại là cột tham chiếu tới khóa chính của bảng khác, dùng để đảm bảo toàn vẹn tham chiếu "
     "giữa hai bảng."),
    ("Chuẩn hóa dữ liệu",
     "Dạng chuẩn 1NF yêu cầu mọi thuộc tính đều nguyên tố, không có nhóm lặp. Dạng chuẩn 2NF yêu cầu "
     "thêm không có phụ thuộc bộ phận vào một phần của khóa. Dạng chuẩn 3NF loại bỏ phụ thuộc bắc cầu "
     "giữa các thuộc tính không khóa. Chuẩn hóa giúp giảm dư thừa và tránh dị thường khi cập nhật."),
    ("Giao dịch và ACID",
     "Giao dịch (transaction) là một nhóm thao tác được thực hiện như một đơn vị. Tính nguyên tử "
     "(Atomicity): hoặc tất cả thao tác thành công, hoặc không thao tác nào được ghi lại. Tính nhất quán "
     "(Consistency), tính cô lập (Isolation) và tính bền vững (Durability): dữ liệu đã commit không bị mất "
     "kể cả khi hệ thống gặp sự cố."),
    ("Chỉ mục",
     "Chỉ mục (index) là cấu trúc dữ liệu phụ, thường là cây B+, giúp tìm bản ghi theo giá trị cột mà "
     "không phải quét toàn bộ bảng. Chỉ mục làm truy vấn đọc nhanh hơn nhưng khiến thao tác ghi chậm hơn "
     "và tốn thêm dung lượng lưu trữ."),
    ("Phép nối JOIN",
     "INNER JOIN chỉ trả về các dòng có giá trị khớp ở cả hai bảng. LEFT JOIN trả về mọi dòng của bảng "
     "bên trái, cột của bảng bên phải nhận NULL nếu không có dòng khớp. Điều kiện nối thường là khóa "
     "ngoại bằng khóa chính."),
]


def make_pdf(path: Path) -> None:
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    font = writer._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    }))
    for text in PDF_PAGES:
        page = writer.add_blank_page(width=612, height=792)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        # Lệnh PDF: chọn font 11pt, khoảng cách dòng 15pt, bắt đầu ở (72, 720), mỗi dòng: (text) Tj T*
        lines = []
        for line in textwrap.wrap(text, 85):
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            lines.append(f"({escaped}) Tj T*")
        stream = DecodedStreamObject()
        stream.set_data(("BT /F1 11 Tf 15 TL 72 720 Td " + " ".join(lines) + " ET").encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    with open(path, "wb") as file:
        writer.write(file)


def make_pptx(path: Path) -> None:
    from pptx import Presentation

    deck = Presentation()
    for title, body in PPTX_SLIDES:
        slide = deck.slides.add_slide(deck.slide_layouts[1])  # layout "Title and Content"
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
    deck.save(path)


if __name__ == "__main__":
    make_pdf(OUT / "graph-algorithms.pdf")
    make_pptx(OUT / "co-so-du-lieu.pptx")
    print("Đã tạo:", OUT / "graph-algorithms.pdf", OUT / "co-so-du-lieu.pptx")
