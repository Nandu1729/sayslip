from scripts import eval as evaluator


def test_evaluation_counts_each_extracted_row_once(monkeypatch, tmp_path):
    row = ["Lakshmi", 600, 0, 0, 0]
    cases = {
        "extraction.jsonl": [{"text": "Lakshmi 600", "rows": [row, row]}],
        "holdout.jsonl": [{"text": "Lakshmi 600", "rows": [row]}],
        "replies.jsonl": [{"text": "haan", "intent": "yes", "wage": 600}],
    }
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(evaluator, "ROOT", tmp_path)
    monkeypatch.setattr(evaluator, "load", cases.__getitem__)

    assert evaluator.main() == 1
    report = (tmp_path / "docs" / "eval.md").read_text(encoding="utf8")
    assert "| Wage rows with every amount correct | 2 | at least 95% | 1/2 (50%) | NO |" in report
