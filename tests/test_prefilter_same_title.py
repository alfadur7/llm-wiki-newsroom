"""prefilter — a same-title copy that slips past by_url and by_path gets a warning, not a reclassification."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from _ingest import prefilter_ingest  # noqa: E402


def test_prefilter_flags_same_title_copy(tmp_path, monkeypatch):
    (tmp_path / "wiki" / "sources").mkdir(parents=True)
    (tmp_path / "wiki" / "sources" / "_source_map.json").write_text(
        '{"by_url": {}, "by_path": {"raw/articles/[Analysis] Open Weights, Closed Data.md": "ow"}}',
        encoding="utf-8")
    folder = tmp_path / "raw" / "articles"
    folder.mkdir(parents=True)
    (folder / "Analysis - Open Weights Closed Data.md").write_text("x", encoding="utf-8")
    (folder / "Another article.md").write_text("x", encoding="utf-8")
    monkeypatch.setattr(prefilter_ingest, "WIKI", tmp_path / "wiki")
    monkeypatch.setattr(prefilter_ingest, "REPO_ROOT", tmp_path)
    new = {g["path"]: g.get("same_title") for g in prefilter_ingest.classify(folder)["genuine_new"]}
    assert new == {"raw/articles/Analysis - Open Weights Closed Data.md": "ow",
                   "raw/articles/Another article.md": None}
