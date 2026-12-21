"""PostToolUse(Bash|PowerShell) — flag pending chain after `tools/lint.py ... --fix`.

Marker SoT: .claude/commands/wiki-lint.md → "Chain Execution Obligation > Chain Markers"
  3 markers — STALE --fix chain · ⚡ ACTION REQUIRED · Claude rewrite instruction block
  Markers come only from an explicit call outside `all` (`all --fix` prints a candidate
  line instead), so the call itself is the chain opt-in — `--yes` only skips a confirmation.
Effect: exit 2 → blocking feedback to Claude (stderr surfaced as system-reminder).

Usage (from lint-chain-guard.sh): hook JSON on stdin — one parse serves both
field extractions (same consolidation as dispatch.py).
"""
import json
import re
import sys
from pathlib import Path

# Accept either separator — PowerShell tab-completes `tools\lint.py`, and a
# forward-slash-only pattern would let that invocation through unguarded.
LINT_RE = re.compile(r"tools[/\\]lint\.py.*--fix")
MARKER_RE = re.compile(r"STALE --fix chain|ACTION REQUIRED|Claude rewrite instruction block")
# lint.py leaves this file when its last run emitted a marker — it covers output
# redirected to a file (`lint.py … > out.txt`), where stdout is empty here.
SENTINEL = Path(__file__).resolve().parents[2] / "tools" / "_lint-chain-pending"

MSG = """[lint-chain-guard] CHAIN PENDING (explicit call = opt-in)

The lint output contains a chain marker (STALE / ACTION REQUIRED / rewrite block).
Markers come only from an explicit `--fix` call outside `all`, so the call already
opted in. Required action in THIS turn:
  1. Do NOT write lint-report.md yet
  2. Do NOT classify the chain as "Remaining work" in the report
  3. Do NOT request user approval before chain entry
  4. Perform the indicated chain (rewrite block / Phase 1·2 derivation / etc.)
  5. Re-run the same lint subcommand to verify PASS
  6. Only then write the report

User gate fires ONLY mid-chain on new theme/cluster slug, major rewrite (>50%),
L2-4 root publication, or ADAPT 3rd same-cause FAIL — never as a chain-entry gate.

Reference: .claude/commands/wiki-lint.md ("Claude Behavior Protocol") + CLAUDE.md (Human Reviewer Gate)."""


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    command = (data.get("tool_input", {}) or {}).get("command", "") or ""
    resp = data.get("tool_response", {})
    if isinstance(resp, dict):
        stdout = resp.get("stdout", "") or resp.get("output", "") or ""
    else:
        stdout = resp if isinstance(resp, str) else ""
    # Only act on lint --fix invocations that emitted a chain marker.
    if not LINT_RE.search(command) or not (MARKER_RE.search(stdout) or SENTINEL.exists()):
        return 0
    # Consume it — left behind, it would block every later command that merely
    # mentions lint.py --fix (a grep, a commit message) until the next lint run.
    SENTINEL.unlink(missing_ok=True)
    print(MSG, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
