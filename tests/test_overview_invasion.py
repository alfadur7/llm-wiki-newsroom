"""Overview anchor-invasion alert — a Desk integration verdict (invasion_ack) is counted
apart, and counted again once it expires."""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from _lint.overview import INVASION_ACK_TTL_DAYS, _anchor_invasion_line  # noqa: E402

ANCHORS = {f"B{i}": "bank" for i in range(6)}
BODY = "\n## Overview\n" + " ".join(f"[[B{i}]]" for i in range(6)) + "\n"


def _page(ack: str = "", ack_date: str | None = None) -> str:
    fm = "---\ntitle: x\n"
    if ack:
        fm += f"invasion_ack: [{ack}]\n"
    if ack_date:
        fm += f"invasion_ack_date: {ack_date}\n"
    return fm + "---\n" + BODY


def test_unacked_invasion_is_red():
    line = _anchor_invasion_line(_page(), "sec", ANCHORS)
    assert "🔴" in line and "Desk integrate/demote verdict" in line and "--fix" not in line


def test_acked_refs_are_counted_apart():
    line = _anchor_invasion_line(_page("B0, B1, B2, B3", date.today().isoformat()), "sec", ANCHORS)
    assert "🔴" not in line and "🟡" not in line and "acked 4" in line and "2 unacked" in line


def test_expired_or_undated_ack_counts_again():
    old = (date.today() - timedelta(days=INVASION_ACK_TTL_DAYS + 1)).isoformat()
    for d in (old, None):
        line = _anchor_invasion_line(_page("B0, B1, B2, B3", d), "sec", ANCHORS)
        assert "🔴" in line and "expired" in line


def test_scalar_ack_future_date_and_stale_ack():
    today = date.today().isoformat()
    page = f"---\ntitle: x\ninvasion_ack: B0\ninvasion_ack_date: {today}\n---\n" + BODY
    assert "acked 1" in _anchor_invasion_line(page, "sec", ANCHORS)          # a scalar value reads as a list
    future = (date.today() + timedelta(days=1)).isoformat()
    assert "expired" in _anchor_invasion_line(_page("B0, B1, B2, B3", future), "sec", ANCHORS)
    assert "no link in the body: ZZ" in _anchor_invasion_line(_page("B0, B1, B2, B3, ZZ", today), "sec", ANCHORS)


def test_expiry_shows_even_below_threshold():
    old = (date.today() - timedelta(days=INVASION_ACK_TTL_DAYS + 1)).isoformat()
    few = f"---\ntitle: x\ninvasion_ack: [B0]\ninvasion_ack_date: {old}\n---\n## Overview\n[[B0]]\n"
    assert "expired" in _anchor_invasion_line(few, "sec", ANCHORS)


def test_ack_present_but_not_foreign_is_not_stale():
    page = _page("B0, OWN", date.today().isoformat()).replace("## Overview\n", "## Overview\n[[OWN]] ")
    assert "no link in the body" not in _anchor_invasion_line(page, "sec", {**ANCHORS, "OWN": "sec"})
