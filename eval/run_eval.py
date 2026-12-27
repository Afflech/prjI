"""Đo chất lượng retrieval bằng bộ câu hỏi có đáp án (eval/questions.json).

Chạy:  .venv/bin/python eval/run_eval.py

Cách đo:
  1. Nạp mọi file trong demo_sources/ vào một DB tạm (không đụng DB thật).
  2. Với mỗi câu hỏi, gọi đúng hàm search() mà API chat dùng -> top 3 citation.
  3. Một citation là ĐÚNG nếu: đúng file nguồn + đúng trang (nếu câu hỏi có trang)
     + đoạn chunk chứa cụm từ "evidence" đã ghi sẵn.
  4. Hit@1 = tỉ lệ câu có citation đúng ở vị trí 1; Hit@3 = có citation đúng trong top 3.
     MRR = trung bình 1/vị trí của citation đúng đầu tiên (không có thì tính 0).
"""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import db as database  # noqa: E402
from app.ingest import extract_pages, file_type, save_source  # noqa: E402
from app.retrieval import search  # noqa: E402


def normalize(text: str) -> str:
    """Gộp khoảng trắng + chữ thường, để so cụm từ không bị lệch vì xuống dòng/hoa thường."""
    return " ".join(text.split()).casefold()


def is_correct(db, citation: dict, question: dict) -> bool:
    if citation["source_title"] != question["source"]:
        return False
    if question["page"] is not None and citation["page"] != question["page"]:
        return False
    text = db.execute("SELECT text FROM chunks WHERE id = ?", (citation["chunk_id"],)).fetchone()[0]
    return normalize(question["evidence"]) in normalize(text)


def evaluate() -> list[dict]:
    """Trả về kết quả từng câu: rank = vị trí citation đúng đầu tiên (1..3), None nếu không có."""
    questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["NOTEBOOKLM_DB_PATH"] = str(Path(tmp) / "eval.db")
        database.init_db()
        db = database.connect()
        db.execute("INSERT INTO notebooks (title) VALUES ('Eval')")
        for path in sorted((ROOT / "demo_sources").iterdir()):
            kind = file_type(path.name)
            save_source(db, 1, path.name, kind, extract_pages(kind, path.read_bytes()))

        results = []
        for q in questions:
            citations = search(db, 1, q["question"])
            rank = next((i for i, c in enumerate(citations, start=1) if is_correct(db, c, q)), None)
            top = citations[0] if citations else None
            results.append({**q, "rank": rank, "top": top})
        db.close()
    return results


def summary(results: list[dict]) -> dict:
    n = len(results)
    return {
        "n": n,
        "hit@1": sum(r["rank"] == 1 for r in results) / n,
        "hit@3": sum(r["rank"] is not None for r in results) / n,
        "mrr": sum(1 / r["rank"] for r in results if r["rank"]) / n,
    }


def main() -> None:
    results = evaluate()

    print("| # | Loại | Câu hỏi | Kỳ vọng | Vị trí đúng | Top 1 trả về |")
    print("|---|---|---|---|---|---|")
    for r in results:
        expected = r["source"] + (f" tr.{r['page']}" if r["page"] else "")
        top = r["top"]
        got = f"{top['source_title']}" + (f" tr.{top['page']}" if top and top["page"] else "") if top else "(không có)"
        print(f"| {r['id']} | {r['type']} | {r['question']} | {expected} | {r['rank'] or '✗'} | {got} |")

    print()
    print("| Nhóm | Số câu | Hit@1 | Hit@3 | MRR |")
    print("|---|---|---|---|---|")
    for name in ("keyword", "paraphrase", "tất cả"):
        group = results if name == "tất cả" else [r for r in results if r["type"] == name]
        s = summary(group)
        print(f"| {name} | {s['n']} | {s['hit@1']:.0%} | {s['hit@3']:.0%} | {s['mrr']:.2f} |")


if __name__ == "__main__":
    main()
