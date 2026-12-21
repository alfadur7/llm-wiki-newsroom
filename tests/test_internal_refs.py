"""`lint graph internal-refs` — the pipeline term "raw" in reader-visible text (sources included)."""
import pytest

import internal_refs as ir
from _lib import raw_term_hits


@pytest.mark.parametrize("text", [
    "Any assessment is outside the raw's scope.", "The authors are not in the raw.", "outside this raw’s scope",
    "The raw carries no date.", "the raw, which points elsewhere", "The claim is absent from raw.", "(see `raw/PDF/x.pdf`)",
    "kept under raw/NewsScrap/x.md"])
def test_work_term_is_flagged(text):
    assert raw_term_hits(text)


@pytest.mark.parametrize("text", [
    "unless the raw data and scripts are released", "its raw [[TrainingData]]", "raw capability", "the raw weights",
    "Program-layer raw data: `x.json`", "This raw, unfiltered output", "the raw file sizes are 4GB", "a raw/processed split", "strawberries", "a draw/loss record", "https://example.com/raw/file.txt"])
def test_ordinary_adjective_passes(text):
    assert not raw_term_hits(text)


def test_source_page_is_scanned_outside_frontmatter(tmp_path, monkeypatch, capsys):
    (tmp_path / "sources").mkdir()
    p = tmp_path / "sources" / "a.md"
    monkeypatch.setattr(ir, "WIKI", tmp_path)
    p.write_text("---\nsource_file: raw/x.md\n---\n<!-- the raw. -->\nBody.\n", encoding="utf-8")
    assert ir.run() == 0
    p.write_text("---\nsource_file: raw/x.md\n---\n<!-- the raw. -->\nIt is not in the raw.\n", encoding="utf-8")
    assert ir.run() == 1
    assert "sources/a.md:5" in capsys.readouterr().out
