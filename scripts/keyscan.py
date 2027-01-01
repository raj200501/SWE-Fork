#!/usr/bin/env python3
"""Fail-closed secret scanner used by the git hooks in .githooks/.

Modes
  --staged            scan every staged blob and path (pre-commit)
  --message FILE      scan a commit message (commit-msg)
  --pre-push          scan blobs and messages of outgoing commits; refs on stdin (pre-push)
  --paths P [P ...]   scan files on disk (used by CI and tests)

Any match, unreadable archive or internal error exits non-zero, which blocks the
git operation. A matched secret is never printed: output names the file, the
rule and the line only. Standard library only, so it runs before any install.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import io
import os
import re
import subprocess
import sys
import tarfile
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

MAX_BLOB_BYTES = 45 * 1024 * 1024      # GitHub warns at 50 MB; refuse earlier.
MAX_UNPACKED_BYTES = 512 * 1024 * 1024  # Bound decompression work per archive.
MAX_DEPTH = 3
ZERO_SHA = "0" * 40

RULES: dict[str, re.Pattern[bytes]] = {
    "google-api-key": re.compile(rb"AIza[0-9A-Za-z_\-]{35}"),
    "google-auth-key": re.compile(rb"AQ\.[0-9A-Za-z_\-]{30,}"),
    "google-oauth-token": re.compile(rb"ya29\.[0-9A-Za-z_\-]{20,}"),
    "huggingface-token": re.compile(rb"\bhf_[A-Za-z0-9]{30,}"),
    "github-token": re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{36,}"),
    "github-fine-grained-token": re.compile(rb"\bgithub_pat_[A-Za-z0-9_]{50,}"),
    "anthropic-key": re.compile(rb"\bsk-ant-[A-Za-z0-9_\-]{20,}"),
    "openai-style-key": re.compile(rb"\bsk-(?:proj-)?[A-Za-z0-9_\-]{32,}"),
    "aws-access-key": re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
    "slack-token": re.compile(rb"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),
    "private-key-block": re.compile(rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY"),
}

BLOCKED_NAMES = re.compile(
    r"(^|/)(\.env(\..+)?|id_(rsa|dsa|ecdsa|ed25519)|.*\.(pem|p12|pfx|keystore))$"
)
ALLOWED_NAMES = re.compile(r"(^|/)\.env\.example$")
LIVE_KEY_VARS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "HF_TOKEN", "ANTHROPIC_API_KEY")


class ScanError(RuntimeError):
    """The scanner could not prove that the content is clean."""


def live_needles() -> dict[str, bytes]:
    """Exact values (and base64 forms) of keys present in this process's environment."""
    needles: dict[str, bytes] = {}
    for var in LIVE_KEY_VARS:
        value = os.environ.get(var, "")
        if len(value) < 16 or value == "proxy-injected":
            continue
        raw = value.encode()
        needles[f"live-value:{var}"] = raw
        # Drop the last characters: base64 of a longer string differs at the tail.
        needles[f"live-value-base64:{var}"] = base64.b64encode(raw)[:-4]
    return needles


def git(*args: str) -> bytes:
    done = subprocess.run(["git", *args], capture_output=True, check=False)
    if done.returncode != 0:
        raise ScanError(f"git {args[0]} failed with exit code {done.returncode}")
    return done.stdout


def unpack(name: str, data: bytes, depth: int) -> Iterator[tuple[str, bytes]]:
    """Yield the members of gzip, tar and zip content so that compression hides nothing."""
    if depth > MAX_DEPTH:
        raise ScanError(f"{name}: archives nested too deeply to scan")
    if data[:2] == b"\x1f\x8b":
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as handle:
            inner = handle.read(MAX_UNPACKED_BYTES + 1)
        if len(inner) > MAX_UNPACKED_BYTES:
            raise ScanError(f"{name}: expands beyond the scan limit")
        yield f"{name}!gunzip", inner
    elif len(data) > 262 and data[257:262] == b"ustar":
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
            for member in archive:
                if member.isfile():
                    handle = archive.extractfile(member)
                    yield f"{name}!{member.name}", handle.read() if handle else b""
    elif data[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(i.file_size for i in archive.infolist()) > MAX_UNPACKED_BYTES:
                raise ScanError(f"{name}: expands beyond the scan limit")
            for info in archive.infolist():
                yield f"{name}!{info.filename}", archive.read(info)


def scan_bytes(name: str, data: bytes, depth: int = 0) -> list[str]:
    """Return one human-readable finding per match. Never includes the matched text."""
    found: list[str] = []
    for rule, pattern in RULES.items():
        for match in pattern.finditer(data):
            line = data.count(b"\n", 0, match.start()) + 1
            found.append(f"{name}:{line}: {rule}")
    for rule, needle in live_needles().items():
        if needle in data:
            line = data.count(b"\n", 0, data.index(needle)) + 1
            found.append(f"{name}:{line}: {rule}")
    try:
        for inner_name, inner in unpack(name, data, depth):
            found.extend(scan_bytes(inner_name, inner, depth + 1))
    except ScanError:
        raise
    except Exception as exc:  # A corrupt archive cannot be shown to be clean.
        raise ScanError(f"{name}: unreadable archive ({type(exc).__name__})") from None
    return found


def scan_blob(path: str, data: bytes) -> list[str]:
    found: list[str] = []
    if BLOCKED_NAMES.search(path) and not ALLOWED_NAMES.search(path):
        found.append(f"{path}: blocked file name")
    if len(data) > MAX_BLOB_BYTES:
        found.append(f"{path}: {len(data)} bytes exceeds the {MAX_BLOB_BYTES}-byte limit")
        return found
    found.extend(scan_bytes(f"(path) {path}", path.encode()))
    found.extend(scan_bytes(path, data))
    return found


def staged() -> Iterable[tuple[str, bytes]]:
    listing = git("diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z")
    for raw in filter(None, listing.split(b"\0")):
        path = raw.decode("utf-8", "surrogateescape")
        entry = git("ls-files", "--stage", "-z", "--", path)
        if entry.startswith(b"160000"):  # Submodule pointer: there is no blob.
            continue
        yield path, git("cat-file", "blob", f":{path}")


def outgoing(stdin: Iterable[str]) -> Iterable[tuple[str, bytes]]:
    seen: set[str] = set()
    for line in stdin:
        parts = line.split()
        if len(parts) != 4 or parts[1] == ZERO_SHA:
            continue
        local, remote = parts[1], parts[3]
        spec = [local, "--not", "--remotes"] if remote == ZERO_SHA else [f"{remote}..{local}"]
        for sha in git("rev-list", *spec).decode().split():
            yield f"message of {sha[:10]}", git("log", "-1", "--format=%B", sha)
            tree = git("diff-tree", "-r", "-z", "--root", "--no-commit-id",
                       "--diff-filter=ACMRT", "-m", sha).split(b"\0")[:-1]
            # strict: an odd field count means git said something unexpected, so block.
            for meta, raw in zip(tree[0::2], tree[1::2], strict=True):
                blob = meta.split()[3].decode()
                if blob in seen or meta.split()[1] == b"160000":
                    continue
                seen.add(blob)
                yield raw.decode("utf-8", "surrogateescape"), git("cat-file", "blob", blob)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--staged", action="store_true")
    mode.add_argument("--message", metavar="FILE")
    mode.add_argument("--pre-push", action="store_true")
    mode.add_argument("--paths", nargs="+")
    args = parser.parse_args(argv)

    findings: list[str] = []
    count = 0
    if args.staged:
        source: Iterable[tuple[str, bytes]] = staged()
    elif args.pre_push:
        source = outgoing(sys.stdin)
    else:
        names = [args.message] if args.message else args.paths
        source = ((n, Path(n).read_bytes()) for n in names)
    for path, data in source:
        count += 1
        findings.extend(scan_blob(path, data))

    if findings:
        print("keyscan: BLOCKED. Possible secret or refused file:", file=sys.stderr)
        for item in findings:
            print(f"  {item}", file=sys.stderr)
        return 1
    print(f"keyscan: {count} item(s) clean", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # Fail closed on every unexpected condition.
        print(f"keyscan: BLOCKED. Scanner error: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
