import asyncio
from time import perf_counter

import pytest

from app.workers.tasks.ingest_feeds import _poll_hosts


@pytest.mark.asyncio
@pytest.mark.parametrize("slots", [1, 2, 4])
async def test_hosts_are_serial_individually_and_bounded_together(slots):
    active = set()
    done = []
    peak = 0

    async def poll(host, key):
        nonlocal peak
        assert host not in active
        active.add(host)
        peak = max(peak, len(active))
        await asyncio.sleep(0.1 if key == 0 else 0.02)
        done.append(key)
        active.remove(host)
        return 0 if key == 2 else 1  # simulated 429 with no items

    targets = [(i // 2, i, f"https://h{i//2}.example/{i}") for i in range(8)]
    start = perf_counter()
    assert await _poll_hosts(targets, poll, slots) == 7
    print(slots, round(1000 * (perf_counter() - start)), done)
    assert peak == slots
    assert slots == 1 or done.index(2) < done.index(0)
