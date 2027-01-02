"""Persist detected notices until their Home Assistant events have been emitted."""

import asyncio
from dataclasses import asdict

from .new_notices import find_new
from .parser import Notice


class NoticeStore:
    """Serialize detection and delivery against the same persistent state."""

    def __init__(self, storage, readback):
        """Wrap a Home Assistant storage object."""
        self._storage = storage
        self._readback = readback
        self._state = None
        self._fired_url = None
        self._lock = asyncio.Lock()

    async def async_load(self):
        """Load state, including queues written by earlier runs."""
        self._state = await self._storage.async_load()

    async def _async_save(self, state):
        """Verify writes because Home Assistant storage can log and suppress write errors."""
        await self._storage.async_save(state)
        if await self._readback().async_load() != state:
            raise OSError("Could not verify the saved notice state")

    @property
    def has_pending(self):
        """Return whether there are notices awaiting delivery."""
        return bool(self._state and self._state.get("pending"))

    def summary(self):
        """Describe the saved state for diagnostics."""
        state = self._state or {}
        return {
            "floor": state.get("floor"),
            "remembered": len(state.get("seen", {})),
            "pending": len(state.get("pending", [])),
        }

    async def async_record(self, first_page, notices, incomplete, reportable, queue=True):
        """Save the new watermark and the pending notices together.

        Only notices accepted by reportable are queued. With queue false the queue is emptied, so
        enabling the event later does not bring old notices.
        """
        async with self._lock:
            state, new = find_new(self._state, first_page, notices, incomplete)
            pending = list((self._state or {}).get("pending", [])) if queue else []
            pending_urls = {item["url"] for item in pending}
            for notice in new:
                if queue and notice.url not in pending_urls and reportable(notice):
                    pending.append(asdict(notice))
                    pending_urls.add(notice.url)
            state["pending"] = pending
            if state != self._state:
                await self._async_save(state)
                self._state = state

    async def async_deliver_one(self, fire, reportable=lambda _notice: True):
        """Fire one event, then checkpoint it. A crash can cause a repeat.

        A notice that the current settings no longer report is dropped without an event.
        """
        async with self._lock:
            if not self.has_pending:
                return False
            notice = Notice(**self._state["pending"][0])
            if self._fired_url != notice.url and reportable(notice):
                fire(notice)
                self._fired_url = notice.url
            state = {**self._state, "pending": self._state["pending"][1:]}
            await self._async_save(state)
            self._state = state
            self._fired_url = None
            return True
