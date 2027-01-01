"""Collect DPMV pages and retain the last successful page data."""


async def collect_pages(page_count, fetch_page, expected_errors, cache):
    """Require page one; use cached copies for failed subsequent pages."""
    notices = {}
    failures = {}
    priority = {}
    invalid = 0
    for number in range(1, page_count + 1):
        try:
            listing = await fetch_page(number)
        except expected_errors as err:
            if number == 1:
                raise
            failures[number] = f"{type(err).__name__}: {err}"
            listing = cache.get(number)
        else:
            cache[number] = listing
        if listing is not None:
            invalid += listing.invalid
            for entry in listing.notices:
                rank = 1 if number in failures else 0
                if entry.url not in priority or rank < priority[entry.url]:
                    notices[entry.url] = entry
                    priority[entry.url] = rank
    return list(notices.values()), failures, invalid
