"""enc.abbr-gloss — `ABBR (gloss)` and the MoS form `Full Name (ABBR)` both count as a gloss."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / ".claude" / "skills" / "encyclopedia-writing"))
import checks  # noqa: E402


def test_gloss_is_accepted_in_both_directions():
    assert checks.find_abbr_violations("The Open Source Initiative (OSI) publishes the OSAID.") == ["OSAID"]
    assert checks.find_abbr_violations("The OSI (Open Source Initiative) publishes it.") == []
    # An abbreviation that merely sits inside a longer parenthetical is not glossed by it.
    assert checks.find_abbr_violations("It was approved (by the OSI board) in 2024.") == ["OSI"]
