"""Chạy bộ evaluation (eval/run_eval.py) như một test: retrieval không được tệ đi."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "eval"))

import run_eval  # noqa: E402


def test_retrieval_quality(monkeypatch):
    monkeypatch.setenv("NOTEBOOKLM_DB_PATH", "")  # để monkeypatch khôi phục biến sau test
    results = run_eval.evaluate()
    keyword = run_eval.summary([r for r in results if r["type"] == "keyword"])
    overall = run_eval.summary(results)

    assert len(results) >= 20
    assert keyword["hit@3"] == 1.0   # câu hỏi dùng đúng từ trong tài liệu: luôn tìm ra
    assert overall["hit@3"] >= 0.95  # BM25 (2026-12-28): 100%; hash embedding cũ: 96%
    assert overall["hit@1"] >= 0.85  # BM25: 93%; hash embedding cũ: 71%
