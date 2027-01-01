"""In-memory file trees with a deterministic archive format.

Everything an agent leaves behind is untrusted. Archives coming out of a container are
parsed in memory and rebuilt from scratch; nothing is ever unpacked onto the host.

Rebuilding normalizes ownership, modes and timestamps, so equal content gives an equal
digest. Compiled Python files are always dropped: with normalized timestamps a stale
``.pyc`` could be taken for current, and a planted one could run in place of the source.
"""
from __future__ import annotations

import gzip
import io
import posixpath
import tarfile
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from swefork.util.jsonio import sha256_hex

FIXED_MTIME = 1_767_225_600  # 2026-01-01T00:00:00Z
AGENT_UID = 1000


class WorkspaceRejected(ValueError):
    """The workspace breaks a size or structure limit. Caused by the agent, not by us."""


@dataclass(frozen=True)
class Limits:
    max_entries: int = 4_000
    max_file_bytes: int = 8 * 1024 * 1024
    max_total_bytes: int = 32 * 1024 * 1024
    max_path_chars: int = 400


@dataclass(frozen=True)
class File:
    data: bytes
    executable: bool = False


@dataclass(frozen=True)
class Link:
    target: str  # Always relative and always inside the tree.


@dataclass(frozen=True)
class Directory:
    pass


Node = File | Link | Directory


def is_bytecode(path: str) -> bool:
    return "__pycache__" in path.split("/") or path.endswith((".pyc", ".pyo"))


def _clean(name: str) -> str:
    """Normalize a member name, refusing anything that could address outside the tree."""
    parts = [part for part in name.split("/") if part not in ("", ".")]
    if name.startswith("/") or ".." in parts or "\0" in name:
        raise WorkspaceRejected(f"unsafe path in archive: {name!r}")
    return "/".join(parts)


class Tree(Mapping[str, Node]):
    """An immutable mapping from relative path to node."""

    def __init__(self, nodes: Mapping[str, Node], notes: Iterable[str] = ()) -> None:
        self._nodes = {path: nodes[path] for path in sorted(nodes)}
        self.notes = tuple(notes)  # What was dropped or rewritten while building the tree.

    def __getitem__(self, path: str) -> Node:
        return self._nodes[path]

    def __iter__(self) -> Iterator[str]:
        return iter(self._nodes)

    def __len__(self) -> int:
        return len(self._nodes)

    def text(self, path: str) -> str:
        node = self._nodes[path]
        if not isinstance(node, File):
            raise KeyError(f"{path} is not a regular file")
        return node.data.decode("utf-8")

    def files(self) -> dict[str, bytes]:
        return {path: node.data for path, node in self._nodes.items() if isinstance(node, File)}

    def overlay(self, other: Mapping[str, Node], delete: Iterable[str] = ()) -> Tree:
        """Replace or add nodes; remove the listed paths together with everything below them."""
        gone = tuple(delete)
        kept = {path: node for path, node in self._nodes.items()
                if not any(path == g or path.startswith(g + "/") for g in gone)}
        return Tree(kept | dict(other), self.notes)

    def filtered(self, keep: Callable[[str], bool]) -> Tree:
        return Tree({path: node for path, node in self._nodes.items() if keep(path)}, self.notes)

    def under(self, prefix: str) -> Tree:
        """The subtree below ``prefix``, with that prefix removed."""
        start = prefix.rstrip("/") + "/"
        return Tree({p[len(start):]: n for p, n in self._nodes.items() if p.startswith(start)}, self.notes)

    def nested(self, prefix: str) -> Tree:
        base = prefix.strip("/")
        return Tree({f"{base}/{path}": node for path, node in self._nodes.items()}, self.notes)

    def merged(self, other: Tree) -> Tree:
        return Tree(self._nodes | dict(other), self.notes + other.notes)

    def to_tar(self) -> bytes:
        """A byte-identical archive for equal trees: sorted names, fixed owner, mode and time."""
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
            for path in self._with_parents():
                node = self._nodes.get(path, Directory())
                info = tarfile.TarInfo(path)
                info.mtime = FIXED_MTIME
                info.uid = info.gid = AGENT_UID
                if isinstance(node, File):
                    info.size = len(node.data)
                    info.mode = 0o755 if node.executable else 0o644
                    archive.addfile(info, io.BytesIO(node.data))
                elif isinstance(node, Link):
                    info.type, info.linkname, info.mode = tarfile.SYMTYPE, node.target, 0o777
                    archive.addfile(info)
                else:
                    info.type, info.mode = tarfile.DIRTYPE, 0o755
                    archive.addfile(info)
        return buffer.getvalue()

    def _with_parents(self) -> list[str]:
        names = set(self._nodes)
        for path in self._nodes:
            while "/" in path:
                path = path.rpartition("/")[0]
                names.add(path)
        return sorted(names)

    @property
    def digest(self) -> str:
        """SHA-256 of the uncompressed archive, so it does not depend on the zlib version."""
        return sha256_hex(self.to_tar())

    def to_gzip(self) -> bytes:
        return gzip.compress(self.to_tar(), compresslevel=9, mtime=0)

    @classmethod
    def from_directory(cls, root: Path) -> Tree:
        """Read a trusted directory from this repository."""
        nodes: dict[str, Node] = {}
        for path in sorted(root.rglob("*")):
            name = path.relative_to(root).as_posix()
            if is_bytecode(name):
                continue
            if path.is_symlink():
                nodes[name] = Link(str(path.readlink()))
            elif path.is_dir():
                nodes[name] = Directory()
            elif path.is_file():
                nodes[name] = File(path.read_bytes(), bool(path.stat().st_mode & 0o111))
        return cls(nodes)

    @classmethod
    def as_submitted(cls, root: Path) -> Tree:
        """Read a directory in which somebody has worked, by the rules for the workspace of an agent.

        For example, a virtual environment holds links to the Python of its machine, which lead nowhere in a container.
        """
        return cls.from_tar(io.BytesIO(cls.from_directory(root).to_tar()))

    @classmethod
    def from_gzip(cls, data: bytes, limits: Limits | None = None) -> Tree:
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            return cls.from_tar(stream, limits)

    @classmethod
    def from_tar(cls, stream: IO[bytes], limits: Limits | None = None,
                 roots: Mapping[str, str] | None = None) -> Tree:
        """Rebuild a tree from an untrusted archive.

        ``roots`` maps an absolute directory inside the container to its name in the
        archive (for example ``/workspace`` to ``workspace``). Absolute links into such a
        directory are rewritten as relative ones; every other absolute link is dropped.
        """
        limits = limits or Limits()
        nodes: dict[str, Node] = {}
        links: dict[str, str] = {}
        notes: list[str] = []
        total = entries = 0
        try:
            with tarfile.open(fileobj=_Capped(stream, limits), mode="r|") as archive:
                for member in archive:
                    entries += 1
                    if entries > limits.max_entries:
                        raise WorkspaceRejected(f"more than {limits.max_entries} files")
                    name = _clean(member.name)
                    if not name or is_bytecode(name):
                        continue
                    if len(name) > limits.max_path_chars:
                        raise WorkspaceRejected("path is too long")
                    if name in nodes or name in links:
                        raise WorkspaceRejected(f"duplicate path in archive: {name!r}")
                    if member.isdir():
                        nodes[name] = Directory()
                    elif member.issym():
                        links[name] = member.linkname
                    elif member.islnk():
                        # A hard link is a second name for the same bytes. Keep both names.
                        source = nodes.get(_clean(member.linkname))
                        if not isinstance(source, File):
                            raise WorkspaceRejected(f"hard link {name!r} has no regular file as its source")
                        nodes[name] = source
                        total += len(source.data)
                        notes.append(f"materialized hard link {name}")
                    elif member.isreg():
                        if member.size > limits.max_file_bytes:
                            raise WorkspaceRejected(f"{name!r} exceeds {limits.max_file_bytes} bytes")
                        handle = archive.extractfile(member)
                        nodes[name] = File(handle.read() if handle else b"", bool(member.mode & 0o111))
                        total += member.size
                    else:
                        notes.append(f"dropped special file {name}")
                    if total > limits.max_total_bytes:
                        raise WorkspaceRejected(f"workspace exceeds {limits.max_total_bytes} bytes")
        except tarfile.TarError as error:
            raise WorkspaceRejected(f"unreadable archive: {error}") from None
        kept, link_notes = _safe_links(nodes, links, roots or {})
        return cls(nodes | kept, notes + link_notes)


class _Capped(io.RawIOBase):
    """Stops reading an endless archive, such as one holding a huge sparse file."""

    def __init__(self, stream: IO[bytes], limits: Limits) -> None:
        self._stream = stream
        self._left = limits.max_total_bytes + limits.max_entries * 2048 + 1024 * 1024

    def read(self, size: int = -1) -> bytes:  # type: ignore[override]
        chunk = self._stream.read(size if size and size > 0 else 65536)
        self._left -= len(chunk)
        if self._left < 0:
            raise WorkspaceRejected("archive stream is larger than the workspace limit")
        return chunk


def _safe_links(nodes: Mapping[str, Node], links: Mapping[str, str],
                roots: Mapping[str, str]) -> tuple[dict[str, Link], list[str]]:
    """Keep links that really stay inside their own top-level root."""
    notes: list[str] = []
    relative: dict[str, str] = {}
    for name, target in links.items():
        if target.startswith("/"):
            inside = next((f"{arc}{target[len(top):]}" for top, arc in roots.items()
                           if target == top or target.startswith(top + "/")), None)
            if inside is None:
                notes.append(f"dropped absolute link {name}")
                continue
            target = posixpath.relpath(inside, posixpath.dirname(name) or ".")
            notes.append(f"made link relative {name}")
        relative[name] = target
    confined = bool(roots)
    while True:
        # Removing one link can change how another resolves, so repeat until stable.
        bad = [name for name in relative if not _stays_inside(name, relative, confined)]
        if not bad:
            return {name: Link(target) for name, target in relative.items()}, notes
        for name in bad:
            del relative[name]
            notes.append(f"dropped escaping link {name}")


def _stays_inside(name: str, links: Mapping[str, str], confined: bool) -> bool:
    """Walk a link one component at a time, following other links as the kernel would.

    Comparing normalized strings is not enough: ``a/link/../x`` leaves the tree if ``link``
    points upwards, although the text looks harmless.
    """
    root = name.split("/")[0] if confined else None
    floor = 1 if confined else 0  # With several roots, a link may not leave its own one.
    here: list[str] = name.split("/")[:-1]
    todo = [*reversed(links[name].split("/"))]
    hops = 0
    while todo:
        part = todo.pop()
        if part in ("", "."):
            continue
        if part == "..":
            if len(here) <= floor:
                return False
            here.pop()
            continue
        here.append(part)
        path = "/".join(here)
        if path in links:
            hops += 1
            if hops > 40:
                return False  # A loop.
            here.pop()
            todo.extend(reversed(links[path].split("/")))
    return root is None or (bool(here) and here[0] == root)
