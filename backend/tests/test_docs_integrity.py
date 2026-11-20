"""Documentation must stay true to itself.

`AGENTS.md` is the engineering authority and says `CLAUDE.md` must be identical to
it. That drifted once (CLAUDE.md lost the Product Vision section), so a cheap test
now guards it: an agent reading only one of the two files cannot be working from
stale rules.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(name: str) -> str:
    # Normalise line endings: the two files may be checked out with CRLF on
    # Windows and LF elsewhere, and that difference is not a content difference.
    return (ROOT / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def test_claude_md_is_identical_to_agents_md() -> None:
    agents = _read("AGENTS.md")
    claude = _read("CLAUDE.md")
    assert agents == claude, (
        "CLAUDE.md has drifted from AGENTS.md. AGENTS.md is the authority: "
        "copy it over CLAUDE.md (they must stay identical)."
    )


def test_agents_md_keeps_the_product_vision_section() -> None:
    # The section that went missing in the drift. If this heading is renamed,
    # update the test rather than deleting it.
    assert "## 15." in _read("AGENTS.md")
