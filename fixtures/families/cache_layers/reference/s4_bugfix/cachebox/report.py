"""Numbers for the status page."""
from cachebox.tiered import TieredCache


def usage(cache: TieredCache) -> dict[str, float]:
    """How full the cache is and how well it works.

    ``hit_rate`` is the share of lookups that found something, rounded to two decimals.
    It is 0.0 as long as nobody has looked anything up.
    """
    found = cache.memory.found + cache.store.found
    missed = cache.store.missed  # what memory misses is looked up in the slow store next
    return {
        "memory_entries": len(cache.memory),
        "store_entries": len(cache.store),
        "store_trips": cache.store.trips,
        "hit_rate": round(found / (found + missed), 2) if found else 0.0,
    }
