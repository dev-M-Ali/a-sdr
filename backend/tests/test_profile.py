"""SSI's profile, numbered for win points (M4)."""

from app.agents.profile import PROFILE_ITEMS, numbered_profile


def test_profile_bullets_are_numbered() -> None:
    assert list(PROFILE_ITEMS) == [f"P{n}" for n in range(1, len(PROFILE_ITEMS) + 1)]
    assert len(PROFILE_ITEMS) >= 6
    assert any("Smart Pods" in text for text in PROFILE_ITEMS.values())
    shown = numbered_profile()
    assert shown.splitlines()[0].startswith("Strategic Systems International")
    assert "P1: " in shown
