"""Exercise the production host scheduler with deterministic simulated I/O.

Run python -m scripts.bench_first_import from backend with development settings.
No publishers, database, worker queue, cache, parser or models are contacted.
Timings are for the scheduler alone, never signup or end-to-end latency.
"""

import asyncio
from time import perf_counter

from app.workers.tasks.ingest_feeds import _poll_hosts


async def replay(size: int, warm: bool, slots: int) -> tuple[int, int, int]:
    # Two feeds per host. Always include a slow, a throttled, a failed and
    # a duplicate-only poll, on different hosts, even in the warm fixture.
    targets = [(i // 2, i, f"https://h{i//2}.example/{i}") for i in range(size)]
    active = set()
    first = None
    start = perf_counter()

    def elapsed():
        return round((perf_counter() - start) * 1000)

    async def poll(host, key):
        nonlocal first
        assert host not in active
        active.add(host)
        assert len(active) <= slots
        try:
            if warm and key >= 10 and key % 5:
                return 0  # simulate reuse without requesting new work
            await asyncio.sleep(0.1 if key == 0 else 0.005)
            if key in (2, 4, 6):
                return 0
            if first is None:
                first = elapsed()
            return 1
        finally:
            active.remove(host)

    fetched = await _poll_hosts(targets, poll, slots)
    assert first is not None and not active
    assert fetched == (10 + (size - 10) // 5 if warm else size) - 3
    return fetched, first, elapsed()


async def main():
    print("feeds,mode,slots,new_items,first_new_ms,all_ms")
    for size in (10, 100, 500):
        for warm in (False, True):
            for slots in (1, 2, 4):
                row = await replay(size, warm, slots)
                print(size, "reuse" if warm else "cold", slots, *row, sep=",", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
