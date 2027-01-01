"""Test durable notice delivery across restarts and storage failures."""

import asyncio
from copy import deepcopy

import pytest

from custom_components.kozmufigyelo.notice_store import NoticeStore
from custom_components.kozmufigyelo.parser import Notice


class MemoryStorage:
    """A storage backend that can fail a write."""

    def __init__(self, data=None):
        self.data = deepcopy(data)
        self.fail = False
        self.silent_failure = False

    async def async_load(self):
        return deepcopy(self.data)

    async def async_save(self, data):
        if self.fail:
            raise OSError("disk unavailable")
        if not self.silent_failure:
            self.data = deepcopy(data)


def notice(day, town="Pécel"):
    """Build a notice with a unique URL and timestamp."""
    return Notice(
        f"Értesítő - {town}",
        f"https://dpmv.hu/hirek/{day}",
        f"2026-12-{day:02} 10:00",
        "",
    )


def matches_town(item):
    """Match the monitored town."""
    return "Pécel" in item.title


async def test_pending_survives_restart_and_is_delivered_once():
    storage = MemoryStorage()
    first = NoticeStore(storage, lambda: storage)
    await first.async_load()
    await first.async_record([notice(18)], [notice(18)], False, matches_town)
    await first.async_record(
        [notice(21), notice(20)],
        [notice(21), notice(20), notice(19, "Gyál")],
        False,
        matches_town,
    )
    assert [item["url"] for item in storage.data["pending"]] == [
        notice(20).url,
        notice(21).url,
    ]

    restarted = NoticeStore(storage, lambda: storage)
    await restarted.async_load()
    await restarted.async_record(
        [notice(21), notice(20)], [notice(21), notice(20)], False, matches_town
    )
    delivered = []
    assert await restarted.async_deliver_one(delivered.append)
    assert await restarted.async_deliver_one(delivered.append)
    assert not await restarted.async_deliver_one(delivered.append)
    assert delivered == [notice(20), notice(21)]
    assert storage.data["pending"] == []


async def test_failed_record_does_not_advance_the_watermark():
    storage = MemoryStorage({"floor": "2026-12-18 10:00", "seen": {}})
    notices = NoticeStore(storage, lambda: storage)
    await notices.async_load()
    storage.fail = True
    with pytest.raises(OSError):
        await notices.async_record([notice(20)], [notice(20)], False, matches_town)
    assert not notices.has_pending
    storage.fail = False
    await notices.async_record([notice(20)], [notice(20)], False, matches_town)
    delivered = []
    assert await notices.async_deliver_one(delivered.append)
    assert delivered == [notice(20)]


async def test_failed_checkpoint_retries_after_restart():
    storage = MemoryStorage()
    notices = NoticeStore(storage, lambda: storage)
    await notices.async_load()
    await notices.async_record([notice(18)], [notice(18)], False, matches_town)
    await notices.async_record([notice(20)], [notice(20)], False, matches_town)
    delivered = []
    storage.fail = True
    with pytest.raises(OSError):
        await notices.async_deliver_one(delivered.append)
    assert delivered == [notice(20)]
    storage.fail = False
    restarted = NoticeStore(storage, lambda: storage)
    await restarted.async_load()
    assert await restarted.async_deliver_one(delivered.append)
    assert delivered == [notice(20), notice(20)]
    assert not restarted.has_pending


async def test_record_and_delivery_do_not_overwrite_each_other():
    storage = MemoryStorage()
    notices = NoticeStore(storage, lambda: storage)
    await notices.async_load()
    await notices.async_record([notice(18)], [notice(18)], False, matches_town)
    await notices.async_record([notice(20)], [notice(20)], False, matches_town)
    delivered = []
    await asyncio.gather(
        notices.async_deliver_one(delivered.append),
        notices.async_record([notice(21)], [notice(21)], False, matches_town),
    )
    while await notices.async_deliver_one(delivered.append):
        pass
    assert delivered == [notice(20), notice(21)]


async def test_silent_storage_failure_does_not_advance_the_watermark():
    storage = MemoryStorage()
    notices = NoticeStore(storage, lambda: storage)
    await notices.async_load()
    await notices.async_record([notice(18)], [notice(18)], False, matches_town)
    storage.silent_failure = True
    with pytest.raises(OSError):
        await notices.async_record([notice(20)], [notice(20)], False, matches_town)
    assert not notices.has_pending
    storage.silent_failure = False
    await notices.async_record([notice(20)], [notice(20)], False, matches_town)
    assert notices.has_pending


async def test_failed_checkpoint_does_not_repeat_in_the_same_process():
    storage = MemoryStorage()
    notices = NoticeStore(storage, lambda: storage)
    await notices.async_load()
    await notices.async_record([notice(18)], [notice(18)], False, matches_town)
    await notices.async_record([notice(20)], [notice(20)], False, matches_town)
    delivered = []
    storage.silent_failure = True
    with pytest.raises(OSError):
        await notices.async_deliver_one(delivered.append)
    storage.silent_failure = False
    assert await notices.async_deliver_one(delivered.append)
    assert delivered == [notice(20)]
    assert not notices.has_pending
