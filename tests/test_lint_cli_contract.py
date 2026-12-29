"""lint.py CLI contract and the chain-marker guard."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import lint  # noqa: E402
from _lint import timeline  # noqa: E402

PAYLOAD = json.dumps({"tool_input": {"command": "python tools/lint.py contradiction --fix > out.txt"},
                      "tool_response": {"stdout": ""}})


def _stub_all(monkeypatch, calls):
    """Replace every check with a recorder — shows whether validation stops the run first."""
    for g, subs in lint.GROUPS.items():
        for s, (label, _fn, acc) in list(subs.items()):
            monkeypatch.setitem(subs, s, (label, lambda _g=g, _s=s, **_k: calls.append((_g, _s)) or 0, acc))


@pytest.mark.parametrize("argv", ["meta --fix", "source --fix", "source --json", "meta --top 3", "overview --yes",
                                  "contradiction theme --fix --yes", "graph structure --json", "graph --json",
                                  "all --json", "graph gaps --top 0"])
def test_unused_flag_is_usage_error(monkeypatch, argv):
    """A flag the invocation does not use exits 2 and runs no check (no silent no-op)."""
    calls = []
    _stub_all(monkeypatch, calls)
    monkeypatch.setattr(sys, "argv", ["lint.py", *argv.split()])
    with pytest.raises(SystemExit) as e:
        lint.main()
    assert e.value.code == 2 and calls == []


@pytest.mark.parametrize("argv", ["graph --fix", "hub --fix", "graph gaps --json --top 5 --gap-type bridge", "--fix",
                                  "all --fix --yes", "contradiction --fix --yes", "hub speakers --min-quotes 2",
                                  "graph drift --threshold 0.1", "staleness some-page", "overview x --fix"])
def test_accepted_flags_pass_validation(monkeypatch, argv):
    calls = []
    _stub_all(monkeypatch, calls)
    monkeypatch.setattr(sys, "argv", ["lint.py", *argv.split()])
    assert lint.main() in (0, 1) and calls


def test_single_sub_json_is_pure_stdout(monkeypatch, capsys):
    label, _fn, acc = lint.GROUPS["graph"]["gaps"]
    monkeypatch.setitem(lint.GROUPS["graph"], "gaps", (label, lambda **_k: print(json.dumps({"a": 1})) or 0, acc))
    monkeypatch.setattr(sys, "argv", ["lint.py", "graph", "gaps", "--json"])
    lint.main()
    assert json.loads(capsys.readouterr().out) == {"a": 1}


def test_aggregate_keeps_usage_code_two(monkeypatch):
    """A check that could not run (2) is not folded into findings (1)."""
    monkeypatch.setitem(lint.GROUPS["meta"], "schema", ("x", lambda **_k: 2, set()))
    monkeypatch.setattr(lint, "ALL_ORDER", [("meta", "schema")])
    monkeypatch.setattr(lint, "INFORMATIONAL", [])
    ns = argparse.Namespace(fix=False, yes=False, json=False)
    assert lint._run_all(ns) == 2
    assert lint._run_group("meta", ns) == 2


def test_timeline_fix_requires_hub_stem(monkeypatch, tmp_path):
    """A mistyped slug creates no file; an existing hub stem gets its skeleton."""
    wiki = tmp_path / "wiki"
    for d in ("timelines", "entities", "concepts"):
        (wiki / d).mkdir(parents=True)
    (wiki / "entities" / "Real.md").write_text("x", encoding="utf-8")
    monkeypatch.setattr(timeline, "WIKI", wiki)
    monkeypatch.setattr(timeline, "TIMELINES_DIR", wiki / "timelines")
    assert timeline.run("Zz-Typo", fix=True) == 2
    assert not (wiki / "timelines" / "Zz-Typo.md").exists()
    timeline.run("Real", fix=True)
    assert (wiki / "timelines" / "Real.md").exists()


def _hook_rc(tmp_path, sentinel: bool) -> int:
    hooks = tmp_path / ".claude" / "hooks"
    hooks.mkdir(parents=True)
    shutil.copy(ROOT / ".claude" / "hooks" / "lint_chain_guard.py", hooks)
    (tmp_path / "tools").mkdir()
    if sentinel:
        (tmp_path / "tools" / "_lint-chain-pending").write_text("x")
    return subprocess.run([sys.executable, "-X", "utf8", str(hooks / "lint_chain_guard.py")], input=PAYLOAD,
                          text=True, encoding="utf-8", capture_output=True).returncode


def test_hook_fires_on_sentinel_with_empty_stdout(tmp_path):
    assert _hook_rc(tmp_path, sentinel=True) == 2
    # Consumed on firing — otherwise it blocks later commands that only mention lint.py --fix.
    assert not (tmp_path / "tools" / "_lint-chain-pending").exists()


def test_hook_silent_without_sentinel_or_marker(tmp_path):
    assert _hook_rc(tmp_path, sentinel=False) == 0


def test_cli_writes_sentinel_on_marker(tmp_path, monkeypatch):
    s = tmp_path / "_lint-chain-pending"
    monkeypatch.setattr(lint, "CHAIN_SENTINEL", s)
    monkeypatch.setattr(lint, "main", lambda: print("STALE --fix chain: x") or 2)
    assert lint._cli() == 2 and s.exists()


def test_only_fix_run_clears_sentinel_even_on_import_failure(tmp_path):
    """A non---fix run leaves a parallel session's sentinel alone; a --fix run clears it even when its imports fail."""
    (tmp_path / "tools").mkdir()
    shutil.copy(ROOT / "tools" / "lint.py", tmp_path / "tools")  # no _lint package → import fails
    s = tmp_path / "tools" / "_lint-chain-pending"
    s.write_text("x")
    run = lambda *a: subprocess.run([sys.executable, str(tmp_path / "tools" / "lint.py"), *a],  # noqa: E731
                                    capture_output=True)
    assert run("hub").returncode and s.exists()
    assert run("contradiction", "--fix").returncode and not s.exists()


def test_all_sweep_prints_candidate_not_chain_marker(monkeypatch, capsys):
    """Under `all --fix` a stale theme map is one candidate line; only an explicit call emits a marker."""
    from _lint import contradiction
    monkeypatch.setattr(contradiction, "is_themes_json_stale", lambda: (True, "probe"))
    contradiction.run(fix=True, sweep=True)
    out = capsys.readouterr().out
    assert "[Candidate] contradiction theme regeneration" in out
    assert not any(m in out for m in lint._CHAIN_MARKERS)
    contradiction.run(fix=True)
    assert "STALE --fix chain" in capsys.readouterr().out


def test_marker_lists_agree():
    """lint.py's sentinel list, the hook pattern and the SoT list name the same markers."""
    sys.path.insert(0, str(ROOT / ".claude" / "hooks"))
    import lint_chain_guard as g
    assert set(g.MARKER_RE.pattern.split("|")) == set(lint._CHAIN_MARKERS)
    doc = (ROOT / ".claude/commands/wiki-lint.md").read_text(encoding="utf-8")
    listed = doc.split("#### Chain Markers (Single SoT)")[1].split("These 3 markers")[0]
    assert listed.count("\n- `") == 3 and all(m in listed for m in lint._CHAIN_MARKERS)


def test_all_run_passes_sweep_and_group_run_does_not(monkeypatch):
    seen = []
    label, _fn, acc = lint.GROUPS["contradiction"]["_target"]
    monkeypatch.setitem(lint.GROUPS["contradiction"], "_target",
                        (label, lambda **k: seen.append(k["sweep"]) or 0, acc))
    monkeypatch.setitem(lint.GROUPS["contradiction"], "theme", ("t", lambda **_k: 0, set()))
    monkeypatch.setattr(lint, "ALL_ORDER", [("contradiction", "_target")])
    monkeypatch.setattr(lint, "INFORMATIONAL", [])
    for argv in ("--fix", "contradiction --fix"):
        monkeypatch.setattr(sys, "argv", ["lint.py", *argv.split()])
        lint.main()
    assert seen == [True, False]
