"""Unified structural lint entry point for the LLM Wiki.

Organized as ten groups mapped onto the wiki's content taxonomy:

  graph         — L2-1↔L2-2 structure, references, and Leiden clusters
                  (structure · orphans · clusters · raw-files · internal-refs)
  hub           — L2-2 hub page coverage (frontmatter + body density + timeline + voice)
                  (speakers · suggestions · schema · voice · body · timeline)
  meta          — meta-doc conventions (CLAUDE.md + .claude/commands/ + .claude/layers/)
                  (schema — integrity + drift + language bundled; future expansion tracked)
  overview      — landscape axis L2-3/L2-4 (wiki/overviews/ + wiki/overview.md)
                  (target-based: <cluster-slug> | aggregate)
  contradiction — conflict axis L2-3 (wiki/contradictions/<theme>.md)
                  (target-based: <theme>; reserved subcmd: `theme`)
  source        — Phase 2 schema (claim atomization + citation type +
                  evidence grade) on wiki/sources/<slug>.md
                  (target-based: <slug>)
  synthesis     — L2-3 Q-A synthesis schema on wiki/syntheses/<slug>.md
                  (target-based: <slug>; advisory mode until seed calibration)
  trail         — L2-3 associative trail schema on wiki/trails/<slug>.md
                  (target-based: <slug>; advisory mode until seed calibration)
  timeline      — L2-2 standalone timeline schema on wiki/timelines/<slug>.md
                  (source-indexed → path flavor; region-regression guard).
                  Distinct from `hub timeline`, which lints the `## Timeline`
                  section embedded in a hub page (target-based: <slug>; advisory).
  staleness     — uniform layer-cascade staleness (reads graph/_dependencies.json:
                  page STALE ⇔ upstream changed after its last_updated). Runs in
                  `all` as INFORMATIONAL (non-gating) — surfaces the stale backlog
                  every sweep without blocking. Gating is deferred until the
                  backlog is triaged; the existing per-type freshness/drift/anchor
                  checks (orthogonal: metadata-hygiene·set-change·semantic) stay.

  all           — run every pass/fail group above, then the INFORMATIONAL subs
                  (graph gaps · hub suggestions/promotion/demotion · staleness).

Usage:
  python tools/lint.py                              # all groups + suggestions (default)
  python tools/lint.py all                          # explicit
  python tools/lint.py graph                        # every subcommand under graph
  python tools/lint.py graph structure              # single subcommand
  python tools/lint.py graph orphans --fix          # subcommand with --fix
  python tools/lint.py graph gaps                   # gap inventory (informational in `all`; backlog only)
  python tools/lint.py graph drift                  # partition stability: quality gap · consensus ARI · split rate (opt-in; expensive)
  python tools/lint.py hub                          # speakers + suggestions + schema + voice + body + timeline
  python tools/lint.py hub speakers --min-quotes 3 --min-sources 3
  python tools/lint.py hub schema
  python tools/lint.py hub voice                    # entity+concept body self-meta voice
  python tools/lint.py hub body                     # body length + `## Connections` link count advisory
  python tools/lint.py hub timeline                 # `## Timeline narrative` ordering·restatement advisory
  python tools/lint.py meta                         # meta schema (integrity + drift + language)
  python tools/lint.py meta schema
  python tools/lint.py overview                     # every overview (L2-3 + L2-4)
  python tools/lint.py overview open-weights
  python tools/lint.py overview aggregate
  python tools/lint.py overview open-weights --fix  # rewrite instructions
  python tools/lint.py contradiction                # every theme MD
  python tools/lint.py contradiction open-training-data-requirement
  python tools/lint.py contradiction --fix          # insert AUTO markers across themes
  python tools/lint.py contradiction theme          # _contradictions_themes.json ↔ MD consistency
  python tools/lint.py contradiction theme --fix    # Claude rewrite instructions for JSON regen
  python tools/lint.py source                       # corpus-level Phase 2 schema diagnosis
  python tools/lint.py source <slug>                # per-file Rubric output
  python tools/lint.py synthesis                     # corpus-level L2-3 synthesis schema
  python tools/lint.py synthesis <slug>             # per-file Rubric output
  python tools/lint.py synthesis <slug> --fix       # skeleton (if missing) + Claude rewrite block
  python tools/lint.py trail                         # corpus-level L2-3 trail schema
  python tools/lint.py trail <slug> [--fix]         # per-file Rubric (+ skeleton/rewrite block)
  python tools/lint.py staleness                     # layer-cascade staleness summary (all pages)
  python tools/lint.py staleness <slug>             # per-page staleness detail

--fix semantics (see .claude/commands/wiki-lint.md → group table):
  graph --fix          → structure --fix (orphan hub stem ↔ source raw-text
                         matching → append `[[<hub>]]` to matched sources'
                         `## Connections`; non-matching hubs deferred as stub body
                         expansion follow-up)
                         + orphans --fix (source ## Connections → hub `sources:` sync)
                         + clusters --fix (regenerate _graph.json +
                         _clusters.json from current wiki — deterministic
                         Leiden rebuild; downstream MD edits skipped)
  hub --fix            → hub schema --fix only (auto-fill deterministic fields:
                         type from directory, last_updated from git log)
  meta --fix           → unsupported (exit 2 — every flag or positional the
                         invocation does not accept is a usage error)
  overview --fix       → with target: skeleton + AUTO markers + Claude rewrite block.
                         without target (inside all --fix): un-aliased cluster-link
                         auto-correction + skeleton for missing cluster overviews.
  contradiction --fix  → AUTO marker migration + missing H2 section placeholder insertion
                         (optional target filter). Stale theme map on an explicit
                         call: theme chain block (inside `all --fix`: one
                         candidate line).
  contradiction theme --fix
                       → Claude rewrite instruction block for regenerating
                         _contradictions_themes.json (Phase 1→2 per Guide). Script
                         never edits the JSON — handoff to Claude only.
  synthesis <slug> --fix
                       → create skeleton if file missing, then Claude rewrite
                         block (authoring handoff w/ roster completion criteria).
  timeline <slug> --fix
                       → same, but <slug> must be an existing entity/concept hub
                         stem (else exit 2, no file created).
  trail <slug> --fix   → same as synthesis (skeleton + Claude rewrite block).
  all --fix            → mechanical repairs that each supporting group allows;
                         the overview Claude rewrite and contradiction theme
                         regeneration are NOT included (a probabilistic-
                         reasoning trigger must be requested explicitly — a
                         stale theme map prints one candidate line, no chain
                         marker)

Exit codes:
  0 — every group passes
  1 — at least one group reports actionable issues
  2 — argument/usage error, or a check could not run (missing artifact)
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
# Chain-marker sentinel, read by lint_chain_guard.py alongside stdout. With the
# output redirected (`lint.py … > out.txt`) the hook sees an empty stdout and
# would miss the marker. Markers come only from `--fix` runs and the hook acts
# only on `--fix` commands, so only a `--fix` run clears it — another lint run
# cannot erase a parallel session's pending sentinel. Cleared before the imports,
# so a run whose import fails does not leave the previous run's sentinel behind.
CHAIN_SENTINEL = Path(__file__).parent / "_lint-chain-pending"
if __name__ == "__main__" and "--fix" in sys.argv:
    CHAIN_SENTINEL.unlink(missing_ok=True)
from _lint import (  # noqa: E402
    structure,
    source_orphans,
    cited_speakers,
    graph_clusters,
    graph_gaps,
    cluster_drift,
    internal_refs,
    meta_schema,
    hub_schema,
    hub_voice,
    hub_body,
    hub_timeline,
    hub_promotion,
    hub_demotion,
    overview,
    contradiction,
    contradiction_theme,
    raw_file_refs,
    suggestions,
    source,
    synthesis,
    trail,
    timeline,
    staleness,
)


# Group → subcommand dispatch table. Three kinds of subcommand entries:
#   - normal: {"<sub>": (label, fn, accepted-kwargs-set)}
#   - target-based (overview): {"_target": (label, fn, accepted)}
#     where the second positional argument is the target, not a subcommand.
#   - hybrid (contradiction): a literal subcommand (e.g. "theme") AND
#     "_target" coexist. Dispatch tries literal first, falls through to
#     _target. Reserved literal slugs are gated by the contradiction_theme
#     RESERVED_SLUGS set so they cannot collide with real theme filenames.
GROUPS: dict = {
    "graph": {
        "structure": ("Page structure",          structure.run,       {"fix"}),
        "orphans":   ("Source↔hub references",   source_orphans.run,  {"json_out", "fix"}),
        "clusters":  ("Cluster health",          graph_clusters.run,  {"json_out", "fix"}),
        "gaps":      ("Gap inventory",           graph_gaps.run,      {"json_out", "gap_type", "top"}),
        "drift":     ("Cluster drift",           cluster_drift.run,   {"json_out", "threshold"}),
        "raw-files": ("Source→raw references",   raw_file_refs.run,   {"fix"}),
        "internal-refs": ("Content→governance refs", internal_refs.run, set()),
    },
    "hub": {
        "speakers":    ("Cited speakers",       cited_speakers.run,  {"json_out", "min_quotes", "min_sources"}),
        "suggestions": ("Page-gap suggestions", suggestions.run,
                        {"json_out", "min_seeds", "min_mentions", "min_pages", "top"}),
        "schema":      ("L2-2 hub frontmatter", hub_schema.run,      {"fix"}),
        "voice":       ("L2-2 hub self-meta voice", hub_voice.run,   set()),
        "body":        ("L2-2 hub body density",    hub_body.run,    set()),
        "timeline":    ("L2-2 hub timeline narrative", hub_timeline.run, set()),
        "promotion":   ("L2-2 hub promotion candidate triage", hub_promotion.run, set()),
        "demotion":    ("L2-2 hub demotion/deletion candidate triage", hub_demotion.run, set()),
    },
    "meta": {
        "schema": ("Meta-doc schema",           meta_schema.run,     set()),
    },
    "overview": {
        "_target": ("Overview scope",           overview.run,        {"fix", "target", "auto_yes"}),
    },
    "contradiction": {
        "theme":   ("Theme derivation (JSON)",  contradiction_theme.run, {"fix"}),
        "_target": ("Contradiction scope",      contradiction.run,   {"fix", "target", "auto_yes", "sweep"}),
    },
    "source": {
        "_target": ("Source schema (Phase 2)",  source.run,          {"target"}),
    },
    "synthesis": {
        "_target": ("Synthesis schema (L2-3)",  synthesis.run,       {"fix", "target"}),
    },
    "trail": {
        "_target": ("Trail schema (L2-3)",       trail.run,           {"fix", "target"}),
    },
    "timeline": {
        "_target": ("Timeline schema (L2-2 path)", timeline.run,      {"fix", "target"}),
    },
    "staleness": {
        "_target": ("Layer-cascade staleness",   staleness.run,       {"target", "top"}),
    },
}

# Order for `all` / default run. `hub suggestions` is informational so we
# surface it last, outside the pass/fail summary — matching the prior UX.
ALL_ORDER = [
    ("graph", "structure"),
    ("graph", "orphans"),
    ("graph", "clusters"),
    ("graph", "raw-files"),
    ("graph", "internal-refs"),
    ("hub", "schema"),
    ("hub", "voice"),
    ("hub", "body"),
    ("hub", "timeline"),
    ("hub", "speakers"),
    ("meta", "schema"),
    ("overview", "_target"),
    ("contradiction", "_target"),
    ("contradiction", "theme"),
    ("source", "_target"),
    ("synthesis", "_target"),
    ("trail", "_target"),
    ("timeline", "_target"),
]
INFORMATIONAL = [("graph", "gaps"), ("hub", "suggestions"), ("hub", "promotion"),
                 ("hub", "demotion"), ("staleness", "_target")]

# Subcommands skipped during group runs (and `all`) because they re-run an
# expensive computation already implicit in the build pipeline. Opt-in only:
# `python tools/lint.py graph drift`, which re-partitions the graph cold.
OPT_IN = {("graph", "drift")}

# Group/sub pairs whose `--fix` action is gated to explicit invocation
# only — when reached through the `all --fix` path, the diagnosis still
# runs but `fix` is forced to False so the trigger emits no probabilistic-
# reasoning instruction block. Matches the overview rule: `overview --fix`
# without a target performs mechanical repairs only, and Claude rewrite
# is reserved for `overview <target> --fix`. For contradiction theme
# there is no target concept, so explicit `contradiction theme --fix`
# is the only path that should emit the regeneration block.
EXPLICIT_FIX_ONLY: set[tuple[str, str]] = {("contradiction", "theme")}


def _kwargs_for(accepted: set, args: argparse.Namespace, target: str | None = None) -> dict:
    kwargs: dict = {}
    if "json_out" in accepted:
        kwargs["json_out"] = args.json
    if "min_quotes" in accepted:
        kwargs["min_quotes"] = args.min_quotes
    if "min_sources" in accepted:
        kwargs["min_sources"] = args.min_sources
    if "fix" in accepted:
        kwargs["fix"] = args.fix
    if "target" in accepted:
        kwargs["target"] = target
    if "auto_yes" in accepted:
        kwargs["auto_yes"] = args.yes
    if "sweep" in accepted:
        kwargs["sweep"] = getattr(args, "sweep", False)
    if "min_seeds" in accepted:
        kwargs["min_seeds"] = args.min_seeds
    if "min_mentions" in accepted:
        kwargs["min_mentions"] = args.min_mentions
    if "min_pages" in accepted:
        kwargs["min_pages"] = args.min_pages
    if "top" in accepted and args.top is not None:
        kwargs["top"] = args.top
    if "threshold" in accepted and args.threshold is not None:
        kwargs["threshold"] = args.threshold
    if "gap_type" in accepted and getattr(args, "gap_type", None):
        kwargs["gap_type"] = args.gap_type
    return kwargs


def _run_one(group: str, sub: str, args: argparse.Namespace, target: str | None = None) -> tuple[str, int]:
    label, fn, accepted = GROUPS[group][sub]
    display_sub = target if sub == "_target" and target else sub
    header = f"{group} {display_sub}" if sub != "_target" or target else group
    # Under `--json` the header goes to stderr — stdout must be one JSON document
    # so a consumer can parse it as is.
    out = sys.stderr if getattr(args, "json", False) and "json_out" in accepted else sys.stdout
    print("=" * 72, file=out)
    print(f"[{label}]  python tools/lint.py {header}", file=out)
    print("=" * 72, file=out)
    rc = fn(**_kwargs_for(accepted, args, target))
    print(file=out)
    return label, rc


def _pos_int(s: str) -> int:
    n = int(s)
    if n < 1:
        raise argparse.ArgumentTypeError("must be 1 or greater")
    return n


# dest → (flag, the kwarg name in a GROUPS accepted set). Same pairs `_kwargs_for` passes.
_FLAGS = {"json": ("--json", "json_out"), "fix": ("--fix", "fix"), "yes": ("--yes", "auto_yes"),
          "top": ("--top", "top"), "threshold": ("--threshold", "threshold"),
          "gap_type": ("--gap-type", "gap_type"), "min_quotes": ("--min-quotes", "min_quotes"),
          "min_sources": ("--min-sources", "min_sources"), "min_seeds": ("--min-seeds", "min_seeds"),
          "min_mentions": ("--min-mentions", "min_mentions"), "min_pages": ("--min-pages", "min_pages")}


def _scope(args: argparse.Namespace) -> list[tuple[str, str]]:
    """The (group, sub) pairs this invocation will actually run."""
    if args.group == "all":
        return ALL_ORDER + INFORMATIONAL
    gm = GROUPS[args.group]
    if args.subcmd in gm and not args.subcmd.startswith("_"):
        return [(args.group, args.subcmd)]
    if args.subcmd is not None:
        return [(args.group, "_target")] if "_target" in gm else []  # main() reports the invalid subcommand
    return [(args.group, s) for s in gm if (args.group, s) not in OPT_IN]


def _reject_unused_args(ap: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    """A flag this invocation does not use is a usage error (exit 2). Dropped
    silently, `meta --fix` exits 0 and reads as if a repair had run. A flag
    given at its default value is not caught — the behavior is identical."""
    scope = _scope(args)
    if not scope:
        return
    accepted = set().union(*(GROUPS[g][s][2] for g, s in scope))
    if len(scope) != 1:
        accepted.discard("json_out")  # several checks' JSON is not one document
    bad = [flag for dest, (flag, kw) in _FLAGS.items()
           if getattr(args, dest) != ap.get_default(dest) and kw not in accepted]
    if args.yes and not args.fix and "--yes" not in bad:
        bad.append("--yes (without --fix)")
    if bad:
        cmd = args.group + (f" {args.subcmd}" if args.subcmd else "")
        ap.error(f"`{cmd}` does not accept: {', '.join(bad)}")


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "group",
        nargs="?",
        default="all",
        choices=["all"] + list(GROUPS.keys()),
        help="Group to run, or 'all' for every group (default).",
    )
    ap.add_argument(
        "subcmd",
        nargs="?",
        default=None,
        help=(
            "For graph/hub/meta: subcommand name (omit to run the whole group). "
            "For overview/contradiction: target (cluster slug / 'aggregate' / theme slug)."
        ),
    )
    ap.add_argument("--json", action="store_true", help="Machine-readable JSON output where supported.")
    ap.add_argument("--min-quotes", type=int, default=3,
                    help="(hub speakers) minimum total quote occurrences (cited multiple times)")
    ap.add_argument("--min-sources", type=int, default=3,
                    help="(hub speakers) minimum distinct source files (appears across several sources)")
    ap.add_argument(
        "--fix", action="store_true",
        help=(
            "Group-scoped mechanical repair. See .claude/commands/wiki-lint.md group table for "
            "what each group's --fix actually does."
        ),
    )
    ap.add_argument(
        "--yes", "-y", action="store_true",
        help=(
            "Skip the create/delete confirmation prompt for `overview --fix` and "
            "`contradiction --fix`. Use only after reviewing the planned changes. "
            "It does not approve any LLM rewrite chain — an explicit call does that."
        ),
    )
    ap.add_argument("--min-seeds", type=int, default=2,
                    help="(hub suggestions) minimum distinct hub seeds for cross-cutting candidates")
    ap.add_argument("--min-mentions", type=int, default=10,
                    help="(hub suggestions) minimum total mentions for mined candidates")
    ap.add_argument("--min-pages", type=int, default=5,
                    help="(hub suggestions) minimum distinct pages for mined candidates")
    ap.add_argument("--top", type=_pos_int, default=None,
                    help="(graph gaps · hub suggestions · staleness) cap the number of results shown")
    ap.add_argument(
        "--threshold", type=float, default=None,
        help="(graph drift) override the default cold-vs-warm relative quality "
             "gap threshold (default 0.005 = 0.5%%; also overridable via "
             "WIKI_LINT_DRIFT_THRESHOLD env var).",
    )
    ap.add_argument(
        "--gap-type", dest="gap_type",
        choices=graph_gaps.VALID_GAP_TYPES, default=None,
        help="(graph gaps) restrict diagnosis to a single gap slug "
             "(Track A auto-backfill: single-source·stale-hub; "
             "Track B operator-decision: bridge; Track C contradiction: orphan-claims·"
             "cap-theme·stale-theme; Track D derivation coverage: synthesis·trail·"
             "timeline. see .claude/operations/gap-detection-rollout.md).",
    )
    args = ap.parse_args()
    _reject_unused_args(ap, args)

    # A shallow clone gives every file the boundary commit's date, so the
    # git-history checks (listed in agents/copyeditor.md) misread staleness.
    try:
        shallow = subprocess.run(
            ["git", "-C", str(Path(__file__).parent), "rev-parse", "--is-shallow-repository"],
            capture_output=True, text=True,
        ).stdout.strip() == "true"
    except OSError:  # git not installed — skip quietly, like the other git callers
        shallow = False
    if shallow:
        print("⚠️ shallow clone — git-history checks (listed in agents/copyeditor.md) misread the "
              "dates of files last changed before the boundary. Run `git fetch --unshallow`, then re-run.",
              file=sys.stderr)

    if args.group == "all":
        if args.subcmd is not None:
            print("ERROR: `all` does not accept a second positional argument.", file=sys.stderr)
            return 2
        return _run_all(args)

    group_map = GROUPS[args.group]

    # Hybrid group dispatch: a literal subcommand (e.g. `theme` under
    # `contradiction`) takes precedence over the `_target` fallback. This
    # keeps `contradiction theme` / `contradiction theme --fix` behaving
    # like a normal subcommand even though the same group also accepts
    # arbitrary theme slugs as targets.
    if (
        args.subcmd is not None
        and args.subcmd in group_map
        and not args.subcmd.startswith("_")
    ):
        _, rc = _run_one(args.group, args.subcmd, args)
        return rc

    # Target-based groups (overview / contradiction with target slug):
    # second positional = target. With no subcmd, fall through to the
    # group runner so hybrid groups execute every member (literal + _target).
    if "_target" in group_map:
        if args.subcmd is None:
            return _run_group(args.group, args)
        return _run_one(args.group, "_target", args, target=args.subcmd)[1]

    # Normal groups: second positional = subcommand (optional).
    if args.subcmd is None:
        return _run_group(args.group, args)

    if args.subcmd not in group_map:
        print(
            f"ERROR: `{args.subcmd}` is not a valid subcommand under `{args.group}`. "
            f"Valid: {sorted(group_map.keys())}",
            file=sys.stderr,
        )
        return 2

    _, rc = _run_one(args.group, args.subcmd, args)
    return rc


def _run_group(group: str, args: argparse.Namespace) -> int:
    """Run every subcommand under a normal (non-target) group."""
    summary: list[tuple[str, int]] = []
    overall = 0
    original_fix = args.fix
    for sub in GROUPS[group]:
        # INFORMATIONAL subs skip the gating loop and surface after the summary.
        if (group, sub) in INFORMATIONAL:
            continue
        if (group, sub) in OPT_IN:
            continue
        # Force fix=False for entries whose --fix is reserved for explicit
        # invocation (see EXPLICIT_FIX_ONLY) — same gating as _run_all. The
        # `_target` stale gate still emits the theme chain on a bare
        # `contradiction --fix`: that explicit call is the chain opt-in.
        args.fix = False if (group, sub) in EXPLICIT_FIX_ONLY else original_fix
        label, rc = _run_one(group, sub, args)
        summary.append((label, rc))
        overall = max(overall, rc)  # keep 2 (check could not run) distinct from 1 (findings)
    args.fix = original_fix

    print("=" * 72)
    print(f"SUMMARY — group `{group}`")
    print("=" * 72)
    for label, rc in summary:
        mark = {0: "OK  ", 1: "FAIL"}.get(rc, "ERR ")
        print(f"  [{mark}] {label}")
    print()

    # Surface this group's informational subs — reported, never gating.
    for g, sub in INFORMATIONAL:
        if g != group:
            continue
        label, fn, accepted = GROUPS[g][sub]
        disp = g if sub == "_target" else f"{g} {sub}"
        print("=" * 72)
        print(f"[{label}]  python tools/lint.py {disp}   (informational — does not affect pass/fail)")
        print("=" * 72)
        rc = fn(**_kwargs_for(accepted, args))
        print()
        # An informational sub's advisory codes (0/1) stay advisory, but its
        # usage code (2 — e.g. a missing build artifact) means the check never
        # ran. Discarding it reports a false pass to anything gating on this
        # invocation's exit status.
        if rc == 2:
            overall = 2

    return overall


def _run_all(args: argparse.Namespace) -> int:
    """Run every group's pass/fail subcommands + informational suggestions."""
    summary: list[tuple[str, int]] = []
    overall = 0
    original_fix = args.fix
    args.sweep = True  # stale theme map → one candidate line (contradiction.run `sweep`)
    for group, sub in ALL_ORDER:
        # Target-based entries in all-run: pass None target → full scope.
        target = None
        # Force fix=False for entries whose --fix is reserved for explicit
        # invocation (e.g. probabilistic regeneration prompts).
        args.fix = False if (group, sub) in EXPLICIT_FIX_ONLY else original_fix
        label, rc = _run_one(group, sub, args, target=target)
        summary.append((label, rc))
        overall = max(overall, rc)  # keep 2 (check could not run) distinct from 1 (findings)
    args.fix = original_fix

    print("=" * 72)
    print("SUMMARY")
    print("=" * 72)
    for label, rc in summary:
        mark = {0: "OK  ", 1: "FAIL"}.get(rc, "ERR ")
        print(f"  [{mark}] {label}")
    print()
    print("Overall: " + ("OK — all checks pass" if overall == 0 else "FAIL — see details above"))

    for group, sub in INFORMATIONAL:
        label, fn, accepted = GROUPS[group][sub]
        disp = group if sub == "_target" else f"{group} {sub}"
        print()
        print("=" * 72)
        print(f"[{label}]  python tools/lint.py {disp}   (informational — does not affect pass/fail)")
        print("=" * 72)
        rc = fn(**_kwargs_for(accepted, args))
        print()
        # An informational sub's advisory codes (0/1) stay advisory, but its
        # usage code (2 — e.g. a missing build artifact) means the check never
        # ran. Discarding it reports a false pass to anything gating on this
        # invocation's exit status.
        if rc == 2:
            overall = 2

    if overall == 2:
        print("Overall: ERROR — a check could not run "
              "(see stderr above); the earlier \"Overall\" line predates it.")

    return overall


_CHAIN_MARKERS = ("STALE --fix chain", "ACTION REQUIRED",
                  "Claude rewrite instruction block")   # SoT: .claude/commands/wiki-lint.md § Chain Markers


class _MarkerTee:
    """Pass stdout through, recording whether a chain marker appeared."""
    def __init__(self, stream):
        self._s, self.hit = stream, False

    def write(self, text):
        self.hit = self.hit or any(m in text for m in _CHAIN_MARKERS)
        return self._s.write(text)

    def __getattr__(self, name):
        return getattr(self._s, name)


def _cli() -> int:
    tee = sys.stdout = _MarkerTee(sys.stdout)
    try:
        return main()
    finally:
        sys.stdout = tee._s
        if tee.hit:
            CHAIN_SENTINEL.write_text("chain marker emitted\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(_cli())
