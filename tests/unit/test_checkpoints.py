"""Stored episodes come back exactly, and a damaged one is never used."""
from __future__ import annotations

import gzip

import pytest

from swefork.checkpoints import CorruptStore, State, Store
from swefork.sandbox.tree import File, Tree


@pytest.fixture
def store(tmp_path) -> Store:
    return Store(tmp_path)


def state(**changes) -> State:
    return State("family", "digest", "tree", path=["t1"], contents=[{"role": "user", "parts": [{"text": "ä"}]}],
                 spent={"requests": 3}, **changes)


def test_round_trip_and_stable_names(store):
    tree = Tree({"workspace/a.py": File(b"x = 1\n"), "workspace/run.sh": File(b"#!/bin/sh\n", executable=True)})
    name = store.put_tree(tree)
    assert store.put_tree(tree) == name and store.get_tree(name).digest == tree.digest
    assert store.get_tree(name)["workspace/run.sh"].executable
    saved = store.put_state(state())
    assert store.get_state(saved) == state() and store.put_state(state()) == saved
    assert store.put_state(state(user={"questions": ["?"]})) != saved


def test_damage_is_noticed(store, tmp_path):
    name = store.put_state(state())
    path = tmp_path / "states" / f"{name}.json.gz"
    path.write_bytes(gzip.compress(gzip.decompress(path.read_bytes()).replace(b'"requests":3', b'"requests":4')))
    with pytest.raises(CorruptStore):
        store.get_state(name)
    first, second = (store.put_tree(Tree({"a": File(data)})) for data in (b"1", b"2"))
    (tmp_path / "trees" / f"{first}.tar.gz").write_bytes((tmp_path / "trees" / f"{second}.tar.gz").read_bytes())
    with pytest.raises(CorruptStore):
        store.get_tree(first)
