"""Tests for partial coverage and page error handling."""

import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location(
    "source_health", Path(__file__).parents[1] / "custom_components/kozmufigyelo/source_health.py"
)
source = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)


def listing(*urls):
    """Return a listing with the given entries."""
    return SimpleNamespace(
        notices=[SimpleNamespace(url=url) for url in urls], invalid=0
    )


class CollectPagesTests(unittest.IsolatedAsyncioTestCase):
    """Check mandatory and optional pages and cached results."""

    async def test_complete_and_deduplicate(self):
        async def fetch(page):
            return listing("same", str(page))

        results, failed, invalid = await source.collect_pages(3, fetch, (ValueError,), {})
        self.assertEqual(len(results), 4)
        self.assertEqual(failed, {})
        self.assertEqual(invalid, 0)

    async def test_later_page_failure_preserves_cached_data(self):
        async def fetch(page):
            if page == 2:
                raise ValueError("HTTP 503")
            return listing(str(page))

        cache = {2: listing("cached")}
        results, failed, _ = await source.collect_pages(3, fetch, (ValueError,), cache)
        self.assertEqual({n.url for n in results}, {"1", "3", "cached"})
        self.assertIn("HTTP 503", failed[2])

    async def test_first_page_failure_is_not_zero_results(self):
        async def fetch(page):
            raise ValueError("unavailable")

        with self.assertRaises(ValueError):
            await source.collect_pages(3, fetch, (ValueError,), {})

    async def test_unexpected_error_is_not_silenced(self):
        async def fetch(page):
            if page == 2:
                raise RuntimeError("bug")
            return listing()

        with self.assertRaises(RuntimeError):
            await source.collect_pages(3, fetch, (ValueError,), {})


    async def test_fresh_page_has_priority_over_cached_and_later_page(self):
        old = SimpleNamespace(url="same", title="old")
        new = SimpleNamespace(url="same", title="new")

        async def fetch(page):
            if page == 1:
                return SimpleNamespace(notices=[new], invalid=0)
            raise ValueError("HTTP 503")

        cache = {2: SimpleNamespace(notices=[old], invalid=0)}
        notices, failures, _ = await source.collect_pages(2, fetch, (ValueError,), cache)
        self.assertEqual(notices[0].title, "new")
        self.assertIn(2, failures)

    async def test_later_fresh_page_has_priority_over_earlier_cached(self):
        old = SimpleNamespace(url="same", title="old")
        new = SimpleNamespace(url="same", title="new")

        async def fetch(page):
            if page == 1:
                return listing("first")
            if page == 2:
                raise ValueError("HTTP 503")
            return SimpleNamespace(notices=[new], invalid=0)

        cache = {2: SimpleNamespace(notices=[old], invalid=0)}
        notices, _, _ = await source.collect_pages(3, fetch, (ValueError,), cache)
        self.assertEqual(next(n for n in notices if n.url == "same").title, "new")
