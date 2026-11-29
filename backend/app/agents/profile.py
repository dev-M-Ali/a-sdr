"""SSI's public profile with its bullets numbered P1…, so a win point can cite what it rests on
(contract: docs/agents/competitor-analyst.md; plan: M4; D-061)."""

from pathlib import Path
from typing import Final

_HERE = Path(__file__).resolve().parent
SSI_PROFILE: Final = (_HERE / "ssi_profile.md").read_text(encoding="utf-8").strip()


def _items(profile: str) -> dict[str, str]:
    bullets = [line[2:].strip() for line in profile.splitlines() if line.startswith("- ")]
    return {f"P{n}": text for n, text in enumerate(bullets, start=1) if text}


PROFILE_ITEMS: Final = _items(SSI_PROFILE)


def numbered_profile() -> str:
    """The profile's source line, then one "P1: …" line per bullet."""
    header = SSI_PROFILE.splitlines()[0]
    return "\n".join([header, *(f"{pid}: {text}" for pid, text in PROFILE_ITEMS.items())])
