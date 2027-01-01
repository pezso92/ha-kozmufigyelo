"""Persist detected notices until their Home Assistant events have been emitted."""

import asyncio
from dataclasses import asdict

from .new_notices import find_new
from .parser import Notice


class NoticeStore:
    """Serialize detection and delivery against the same persistent state."""

    def __init__(self, storage):
        """Wrap a Home Assistant storage object."""
        self._storage = storage
        self._state = None
        self._lock = asyncio.Lock()

    async def async_load(self):
        """Load state, including queues written by earlier runs."""
        self._state = await self._storage.async_load()

    @property
    def has_pending(self):
        """Return whether there are notices awaiting delivery."""
        return bool(self._state and self._state.get("pending"))

    async def async_record(self, first_page, notices, pages_failed, matches_town):
        """Save the new watermark and matching pending notices together."""
        async with self._lock:
            state, new = find_new(self._state, first_page, notices, pages_failed)
            pending = list((self._state or {}).get("pending", []))
            pending_urls = {item["url"] for item in pending}
            for notice in new:
                if notice.url not in pending_urls and matches_town(notice):
                    pending.append(asdict(notice))
                    pending_urls.add(notice.url)
            state["pending"] = pending
            if state != self._state:
                await self._storage.async_save(state)
                self._state = state

    async def async_deliver_one(self, fire):
        """Fire one event, then checkpoint it. A crash can cause a repeat."""
        async with self._lock:
            if not self.has_pending:
                return False
            notice = Notice(**self._state["pending"][0])
            fire(notice)
            state = {**self._state, "pending": self._state["pending"][1:]}
            await self._storage.async_save(state)
            self._state = state
            return True
