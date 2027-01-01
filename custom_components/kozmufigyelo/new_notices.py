"""Tell new notices from old ones that only reappear in the listing."""


def find_new(stored, first_page, notices, pages_failed):
    """Return the state to store and the notices published since the previous check.

    The oldest notice of the first page is the floor. The first page is always read, so a
    notice above the previous floor would have been seen already if it had existed then.
    Older notices can surface later, for example when a failed page recovers or the
    provider deletes an item. They are never new.
    """
    floor = min(notice.published for notice in first_page)
    current = {notice.url: notice.published for notice in notices}
    if not stored:
        new, seen = [], current
    else:
        previous = stored["floor"]
        new = [n for n in notices if n.published > previous and n.url not in stored["seen"]]
        seen = {**stored["seen"], **current}
        # New notices may be waiting on a failed page, so do not move the floor past them.
        floor = previous if pages_failed else max(floor, previous)
    # Anything at or below the floor is old by definition, so its link need not be kept.
    state = {"floor": floor, "seen": {u: p for u, p in seen.items() if p > floor}}
    return state, sorted(new, key=lambda notice: notice.published)
