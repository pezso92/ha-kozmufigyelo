"""Tests for partial coverage and page error handling."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

spec = importlib.util.spec_from_file_location('source_health', Path(__file__).parents[1] / 'custom_components/kozmufigyelo/source_health.py')
source = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)

class CollectPagesTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_and_deduplicate(self):
        async def fetch(page):
            return [SimpleNamespace(url='same'), SimpleNamespace(url=str(page))]
        results, failed = await source.collect_pages(3, fetch, (ValueError,))
        self.assertEqual(len(results), 4)
        self.assertEqual(failed, [])

    async def test_later_page_failure_preserves_fresh_first_page(self):
        async def fetch(page):
            if page == 2: raise ValueError('unavailable')
            return [SimpleNamespace(url=str(page))]
        results, failed = await source.collect_pages(3, fetch, (ValueError,))
        self.assertEqual({n.url for n in results}, {'1', '3'})
        self.assertEqual(failed, [2])

    async def test_first_page_failure_is_not_zero_results(self):
        async def fetch(page):
            raise ValueError('unavailable')
        with self.assertRaises(ValueError):
            await source.collect_pages(3, fetch, (ValueError,))

    async def test_unexpected_error_is_not_silenced(self):
        async def fetch(page):
            if page == 2: raise RuntimeError('bug')
            return []
        with self.assertRaises(RuntimeError):
            await source.collect_pages(3, fetch, (ValueError,))
