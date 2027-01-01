"""Collect pages while explicitly reporting incomplete coverage."""

async def collect_pages(page_count, fetch_page, expected_errors):
    """The first page is required; later failed pages produce partial results."""
    notices = {}
    failed = []
    for number in range(1, page_count + 1):
        try:
            entries = await fetch_page(number)
        except expected_errors:
            if number == 1:
                raise
            failed.append(number)
            continue
        for entry in entries:
            notices[entry.url] = entry
    return list(notices.values()), failed
