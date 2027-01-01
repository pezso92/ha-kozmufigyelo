"""Tests for telling new notices from resurfacing old ones."""

from custom_components.kozmufigyelo.new_notices import find_new
from custom_components.kozmufigyelo.parser import Notice


def notice(day, url=None):
    """Build a notice published on a day of December."""
    return Notice("Értesítő", url or f"https://dpmv.hu/hirek/{day}", f"2026-12-{day:02} 10:00", "")


def check(stored, first, later=(), failed=False):
    """Run one check and return the state and the days of new notices."""
    first, later = [notice(d) for d in first], [notice(d) for d in later]
    state, new = find_new(stored, first, [*first, *later], failed)
    return state, [int(n.published[8:10]) for n in new]


def test_first_check_reports_nothing_and_repeat_is_silent():
    state, new = check(None, [20, 18], [15])
    assert new == []
    assert check(state, [20, 18], [15]) == (state, [])


def test_new_notices_are_reported_oldest_first():
    state, _ = check(None, [20, 18], [15])
    state, new = check(state, [23, 22], [20, 18])
    assert new == [22, 23]
    assert check(state, [23, 22], [20, 18])[1] == []


def test_recovered_page_and_deleted_item_bring_no_old_notices():
    state, _ = check(None, [20, 18], failed=True)
    state, new = check(state, [20, 18], [15, 12])
    assert new == []
    # The 20th was deleted, so an older notice moves up.
    assert check(state, [18, 15], [12, 9])[1] == []


def test_deleted_item_does_not_lower_the_floor():
    state, _ = check(None, [20, 18], [15])
    state, _ = check(state, [18, 10], [9])
    assert check(state, [18, 10], [12])[1] == []


def test_new_notice_on_failed_page_is_reported_after_recovery():
    state, _ = check(None, [20, 18], [15])
    state, new = check(state, [26, 25], failed=True)
    assert new == [25, 26]
    assert check(state, [26, 25], [23, 20])[1] == [23]


def test_state_stays_small():
    state, _ = check(None, [2, 1])
    for day in range(3, 29):
        state, new = check(state, [day, day - 1], [day - 2])
        assert new == [day]
        assert len(state["seen"]) <= 2


def test_notice_at_the_floor_is_not_reported():
    """Avoid reporting old notices that reappear at the time boundary."""
    state, _ = check(None, [20, 18])
    first = [notice(20), notice(18, "https://dpmv.hu/hirek/another")]
    _, new = find_new(state, first, first, False)
    assert new == []
