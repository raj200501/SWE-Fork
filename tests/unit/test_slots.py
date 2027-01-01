"""The limit on containers holds between threads, and a failed task gives its place back."""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from swefork.sandbox.slots import container_slot


def test_never_more_than_the_limit(tmp_path):
    lock, running, most = threading.Lock(), 0, 0

    def work(_: int) -> None:
        nonlocal running, most
        with container_slot(3, tmp_path):
            with lock:
                running += 1
                most = max(most, running)
            time.sleep(0.01)
            with lock:
                running -= 1

    with ThreadPoolExecutor(12) as pool:
        list(pool.map(work, range(40)))
    assert most == 3


def test_a_place_is_free_again_after_an_error(tmp_path):
    for _ in range(3):
        with pytest.raises(RuntimeError), container_slot(1, tmp_path):
            raise RuntimeError
    with container_slot(1, tmp_path) as index:
        assert index == 0
