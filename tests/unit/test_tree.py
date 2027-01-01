"""Hostile archives must be neutralized without losing legitimate files."""
from __future__ import annotations

import io
import os
import tarfile

import pytest

from swefork.sandbox.tree import Directory, File, Limits, Link, Tree, WorkspaceRejected

ROOTS = {"/workspace": "workspace", "/tmp": "tmp"}


def archive(*members: tuple) -> io.BytesIO:
    """Each member is (name, type, payload), where payload is bytes or a link target."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name, kind, payload in members:
            info = tarfile.TarInfo(name)
            info.type = kind
            if kind == tarfile.REGTYPE:
                info.size = len(payload)
                tar.addfile(info, io.BytesIO(payload))
            else:
                info.linkname = payload or ""
                tar.addfile(info)
    buffer.seek(0)
    return buffer


REG, SYM, LNK, DIR, FIFO = (tarfile.REGTYPE, tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.DIRTYPE, tarfile.FIFOTYPE)


def test_equal_content_gives_equal_bytes_whatever_the_input_order():
    one = Tree({"b.py": File(b"2"), "a/x.py": File(b"1", True), "empty": Directory()})
    two = Tree({"empty": Directory(), "a/x.py": File(b"1", True), "b.py": File(b"2")})
    assert one.to_tar() == two.to_tar() and one.to_gzip() == two.to_gzip()
    assert Tree.from_gzip(one.to_gzip()).digest == one.digest


def test_round_trip_keeps_modes_links_and_empty_directories():
    tree = Tree({"run.sh": File(b"#!", True), "link": Link("run.sh"), "empty": Directory()})
    back = Tree.from_gzip(tree.to_gzip())
    assert dict(back) == dict(tree)


def test_a_folder_in_which_somebody_worked_is_read_like_the_workspace_of_an_agent(tmp_path):
    (tmp_path / "app.py").write_text("1")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "python3").symlink_to("/usr/bin/python3")
    os.mkfifo(tmp_path / "pipe")  # Reading it would wait for ever.
    tree = Tree.as_submitted(tmp_path)
    assert set(tree) == {".venv", "app.py"} and "absolute link" in tree.notes[0]


def test_hard_linked_files_keep_every_name():
    tree = Tree.from_tar(archive(("workspace/a.py", REG, b"code"), ("workspace/b.py", LNK, "workspace/a.py")))
    assert tree.files() == {"workspace/a.py": b"code", "workspace/b.py": b"code"}
    assert tree.notes == ("materialized hard link workspace/b.py",)


def test_hard_link_without_a_source_is_an_error_not_a_silent_drop():
    with pytest.raises(WorkspaceRejected, match="hard link"):
        Tree.from_tar(archive(("workspace/b.py", LNK, "workspace/gone.py")))


@pytest.mark.parametrize("target", ["/etc/passwd", "/workspacevil/x", "../../etc/passwd", "../tmp/x", "self"])
def test_absolute_escaping_cross_root_and_looping_links_are_dropped(target):
    tree = Tree.from_tar(archive(("workspace/self", SYM, target), ("workspace/ok.py", REG, b"1")), roots=ROOTS)
    assert list(tree) == ["workspace/ok.py"] and len(tree.notes) == 1


def test_link_that_escapes_only_through_another_link_is_dropped():
    # Textually deep/a/b/up/../../x is deep/a/x. Really it leaves the workspace.
    tree = Tree.from_tar(archive(
        ("workspace/deep/a/b/up", SYM, "../../.."), ("workspace/sneaky", SYM, "deep/a/b/up/../../x")), roots=ROOTS)
    assert list(tree) == ["workspace/deep/a/b/up"]


def test_absolute_link_into_the_workspace_is_made_relative():
    tree = Tree.from_tar(archive(("workspace/pkg/data.json", REG, b"{}"),
                                 ("workspace/sub/alias", SYM, "/workspace/pkg/data.json")), roots=ROOTS)
    assert tree["workspace/sub/alias"] == Link("../pkg/data.json")


def test_bytecode_and_special_files_are_removed():
    tree = Tree.from_tar(archive(("w/a.py", REG, b"1"), ("w/__pycache__/a.cpython-312.pyc", REG, b"evil"),
                                 ("w/b.pyc", REG, b"evil"), ("w/pipe", FIFO, None)))
    assert list(tree) == ["w/a.py"] and tree.notes == ("dropped special file w/pipe",)


@pytest.mark.parametrize("name", ["../up.py", "/abs.py", "a/../../b"])
def test_member_names_cannot_address_outside(name):
    with pytest.raises(WorkspaceRejected, match="unsafe path"):
        Tree.from_tar(archive((name, REG, b"x")))


def test_duplicate_names_are_refused():
    with pytest.raises(WorkspaceRejected, match="duplicate"):
        Tree.from_tar(archive(("a", REG, b"1"), ("a", REG, b"2")))


@pytest.mark.parametrize("limits", [Limits(max_entries=2), Limits(max_file_bytes=10), Limits(max_total_bytes=25)])
def test_each_limit_is_enforced(limits):
    with pytest.raises(WorkspaceRejected):
        Tree.from_tar(archive(*((f"f{i}", REG, b"x" * 11) for i in range(3))), limits)


def test_endless_stream_is_cut_off():
    class Endless(io.RawIOBase):
        served = 0

        def read(self, size=-1):
            Endless.served += size
            return b"\0" * size if Endless.served < 1 << 30 else b""

    info = tarfile.TarInfo("sparse.bin")
    info.size = 10 * 1024**3
    head = io.BytesIO(info.tobuf())

    class Joined(io.RawIOBase):
        def read(self, size=-1):
            return head.read(size) or Endless().read(size)

    with pytest.raises(WorkspaceRejected):
        Tree.from_tar(Joined(), Limits(max_file_bytes=1 << 40, max_total_bytes=1 << 20))
    assert Endless.served < 64 * 1024 * 1024


def test_overlay_replaces_adds_and_deletes():
    base = Tree({"a": File(b"1"), "d/x": File(b"2"), "d/y": File(b"3"), "dd": File(b"4")})
    out = base.overlay({"a": File(b"9"), "n": File(b"5")}, delete=["d"])
    assert out.files() == {"a": b"9", "dd": b"4", "n": b"5"}
    assert base.files()["a"] == b"1"
