"""Pinned public datasets, the open-access check, and the only code here that downloads anything."""
from __future__ import annotations

import hashlib
import json
import os
import struct
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from swefork.util.jsonio import digest, sha256_hex, write_json

HUB = "https://huggingface.co"
TAIL_BYTES = 1 << 19  # One request covers the footer of every Parquet file used here.
MERGE_GAP = 1 << 16   # Column chunks closer than this are fetched together.
RETRIES = 5


class NotOpen(RuntimeError):
    """The Hub does not say, in so many words, that anybody may read this dataset."""


class DownloadError(RuntimeError):
    """The bytes received are not the bytes that were pinned."""


@dataclass(frozen=True)
class Source:
    repo: str
    revision: str  # A full commit id. Tags and branches can move.
    licence: str


@dataclass(frozen=True)
class RemoteFile:
    path: str
    size: int
    checksum: str  # SHA-256 for large files. The Hub lists small ones by git blob id (SHA-1) instead.


AGENTLOGS = Source("risenlab/agentlogs", "25549ec57745fdf174620c1e75d7fd02d9c4dc22", "cc-by-4.0")

# The personal uploads with this tag on 2027-01-01, oldest first, so that a copy comes after its original. Left out are
# three that only copy uploads in this list, and a collection of other people's uploads. The ids of personal uploads are
# the names of people's accounts. They are not written here: each pin is the start of the SHA-256 of the id, and the
# commit.
DATACLAW_TAG = "dataclaw"
DATACLAW_PINS = {
    "7f66abd4cf5a7178": "b925056b0539a8bd28a06417dca464aac6ba7bdb",
    "8ad318c0033db0bf": "8c9543389161e80628dcb183b30f8c6be04f627a",
    "05c3c794de35e4e5": "f097b4788f08422922c16826c29a1fc5758bb20d",
    "d9c7a364038a5708": "e6aff5fa4941ef1cbfcbca7bf09ac04506d22691",
    "84c2c0ca332c72dc": "33780c77b955a844c9c1be2f00801def0d407c45",
    "8a9b89a2bd14f6a4": "dda6aeef0fe246389accb238e7942db34e6a3c13",
    "a36da89279c864ef": "fd6ee0f00777ad973855063590db1d7412df4e2a",
    "12b8f43e8f4f4950": "3e42293f1d87cce2d3eb98e636f29506680b4e1f",
    "63feca379a073a99": "36cd09dfe8f1eac20f62d67709992016320a08f1",
    "df301ebdc4c9e783": "f53d449c67c3882e83704cd25ee1acd590e231da",
    "f3f404e566820e7e": "96e52d19e236676f323cc41916daab006a6ac2e2",
    "30c62729715b3e74": "7a3f4eb52586ce40c01d673e2b0aa3d93008f297",
    "553a391f5b910c72": "f93f5476b723ab3a1484cc48cacd1cd761f715ef",
    "78f208edace7ef8a": "1c2289df58a5f77e09a0360956cb72682f4b269d",
    "b6d83550137c3f8c": "b4fe9927704fbed51b1d03dbb4d099294c9e0c36",
    "2ceb29d587bf03c3": "a89cd3eae680c7e6bf56bbba3a6e4c300f8848f9",
    "fa9f688e8b79ac28": "821048832837a4fb9434994f9211919278093a90",
    "a1f2fe2c5359a8cc": "98a7d6ffad5b3ea5272df4aab890e4d7ac87976f",
    "6c1d04b6c2882668": "135c8a6de3dacaa7eeaa838cf662fee3b04ccf09",
    "c0954f6251f578d8": "7358ca1162e0e377d5b61026986ade782c561286",
    "b5a39f8a317f26d1": "9cd6f04f05da108b8856fddb9928e73137391ba0",
    "e3b29a5c1bbedeb6": "f5157333cbc22489661122a9bc5347b137144900",
    "edee98734372e869": "16f9880b224a2c175286bef35406c53444db2e6f",
    "47e690bd785b6d3d": "44e33a9ba9f261e0c69c00637f42b672cf2f7532",
    "45ca909c1474a272": "b92d400210a65d6f1f4acc1f9d9f49da9ffd2d02",
    "630cc568771dd6cf": "74486900347ff26807cc3110344b3be4f4841504",
    "1af575b04f2356ff": "9262b8a295d052f5f22a6c6b3e763330053461e6",
    "feb8e9401127fda6": "dd4600847b9c56f4d97d8b82d700480b9875817e",
    "beafbe75193be2c1": "0ffa574690ed44f80648ccee7644fd7665a4d51f",
    "60e334c90cb38145": "2ac84737812defdc1b3a8482c4897205534ab327",
    "f87bfb9c404c4cc8": "9fe66122e3ca45a3dca51fcebc7d331dba372254",
    "65aea82aa65e548e": "778b4154d97d7d5f5f88ad0afa39ba73d6d2b715",
    "7aabad25a848c7e8": "176261a39bac4156e6bb060e034f6d6ed07f5212",
    "d50f645b0fdcd303": "4575bf5f0d81f330f49ab0c29bc537708f633ef8",
    "b9ccb9c8ff138614": "cdfd70a1c88280130f470ca439292ea42b52a3c7",
    "8e712695e6a3ef6e": "f500a7789f7b7c82ebff5a2894cbd61bd0936ec1",
    "13a5bd01ed348e8f": "7024125be5b368e07f5bad36d70eb862c567e702",
    "695f65342addbf4e": "1138b0882be9e306bb2b4276146e80abca68c37d",
    "00eb0fc46d312fa1": "1268b6618d57d75d5df8ffc8d3af25d1c7629c39",
    "845f12de2c6dc0f3": "4d3a800a20de4e7468af858fbdc2b2454717074c",
    "6bf19353a7b6e66b": "3fcd9d92ca9eaf2d5b8377a7c505626880249171",
    "763d5e9ef7fa37ed": "50d0d82b7867f66ad6ccd1bf004acbe281ea659e",
    "3358f5610d7fd391": "37a53ac4d696dea4e29ec151d049b0a60a54350e",
    "c50c69b31f834382": "333b663a87188c1a76f09508b43d80fabc38e11e",
    "01c51fa315fd6a9f": "50fbf2bd5ac086f8d34554c9fe6a5b464b5991c0",
    "ef3ee727872f1b0f": "22e9073bd7991b4ef27b7660cbf6141106966f71",
    "e34cf41a56da663a": "7e1a02ca3b0fd420c91d32e8d7d7c8b0bdcce833",
    "c8abaad3117f079f": "9a2d1c5b25966b5bb865564919d1cfa843262120",
    "0c4ce60f00cc364e": "85ba9fc4fec0cb77e5178d673310512675d8f27f",
}


def require_open(source: Source, record: dict[str, Any]) -> None:
    """Refuse a dataset unless its public API record says it is open.

    A download that works proves nothing: a machine may attach a token without telling anyone.
    """
    if record.get("gated") is not False or record.get("private") is not False or record.get("disabled"):
        raise NotOpen(f"{source.repo}: gated={record.get('gated')!r}, private={record.get('private')!r}")
    if record.get("id") != source.repo or record.get("sha") != source.revision:
        raise NotOpen(f"{source.repo}: the Hub answered for another dataset or revision than the pinned one")
    if f"license:{source.licence}" not in record.get("tags", []):
        raise NotOpen(f"{source.repo}: the licence is not {source.licence}")


def _request(url: str, byte_range: str | None = None) -> tuple[bytes, str]:
    """Body and Content-Range header of one GET request, with retries."""
    headers = {"Range": f"bytes={byte_range}"} if byte_range else {}
    for attempt in range(1, RETRIES + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=180) as reply:
                return reply.read(), reply.headers.get("Content-Range") or ""
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
            if attempt == RETRIES or getattr(error, "code", 500) in (401, 403, 404):
                raise DownloadError(f"{url.partition('?')[0]}: {type(error).__name__}") from None
            time.sleep(2 * attempt)
    raise AssertionError("unreachable")


def hub_record(source: Source) -> dict[str, Any]:
    body, _ = _request(f"{HUB}/api/datasets/{source.repo}/revision/{source.revision}?blobs=true")
    return json.loads(body)


def hub_listing(tag: str) -> list[str]:
    """Ids of the public datasets with a tag."""
    body, _ = _request(f"{HUB}/api/datasets?filter={tag}&limit=1000")
    return [item["id"] for item in json.loads(body)]


def dataclaw_uploads(listing: Callable[[str], list[str]] = hub_listing) -> list[Source]:
    """The pinned uploads in their fixed order, found again through their tag."""
    ids = {sha256_hex(name.encode())[:16]: name for name in listing(DATACLAW_TAG)}
    if gone := [pin for pin in DATACLAW_PINS if pin not in ids]:
        raise DownloadError(f"no longer listed under the tag {DATACLAW_TAG}: {gone}")
    return [Source(ids[pin], revision, "mit") for pin, revision in DATACLAW_PINS.items()]


@dataclass(frozen=True)
class OpenDataset:
    """A dataset that passed the check. Only ``open_dataset`` makes one, and only this class downloads."""

    source: Source
    folder: Path
    files: dict[str, RemoteFile]

    def _url(self, path: str) -> str:
        return f"{HUB}/datasets/{self.source.repo}/resolve/{self.source.revision}/{path}"

    def whole_file(self, path: str) -> Path:
        """Download a complete file and compare its checksum with the one the Hub lists."""
        target, remote = self.folder / path, self.files[path]
        if target.exists() and target.stat().st_size == remote.size:
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        seen = hashlib.sha256() if len(remote.checksum) == 64 else hashlib.sha1(f"blob {remote.size}\0".encode())
        with open(part, "wb") as stream:
            for start in range(0, remote.size, 1 << 25):
                block, _ = _request(self._url(path), f"{start}-{min(start + (1 << 25), remote.size) - 1}")
                seen.update(block)
                stream.write(block)
        if seen.hexdigest() != remote.checksum:
            part.unlink()
            raise DownloadError(f"{path}: the checksum differs from the listed one")
        os.replace(part, target)
        return target

    def columns(self, path: str, columns: Iterable[str], row_group: int | None = None) -> Path:
        """Mirror only the footer and the wanted column chunks of a Parquet file.

        The copy is a sparse file in which every byte keeps its original offset, so DuckDB can read it as
        usual. A column or row group that was not fetched is a hole, and reading a hole raises an error.
        """
        wanted = tuple(columns)
        part_name = "all" if row_group is None else f"rg{row_group}"
        target = self.folder / f"{path.removesuffix('.parquet')}.{part_name}.{digest(wanted)[:8]}.parquet"
        if target.exists():
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        tail, content_range = _request(self._url(path), f"-{TAIL_BYTES}")
        size = int(content_range.rpartition("/")[2])
        if tail[-4:] != b"PAR1" or struct.unpack("<I", tail[-8:-4])[0] + 8 > len(tail):
            raise DownloadError(f"{path}: no complete Parquet footer in the last {TAIL_BYTES} bytes")
        with open(part, "wb") as stream:
            stream.truncate(size)
            stream.seek(size - len(tail))
            stream.write(tail)
        with open(part, "r+b") as stream:
            for start, end in merge_ranges(column_chunks(part, wanted, row_group)):
                block, _ = _request(self._url(path), f"{start}-{end - 1}")
                if len(block) != end - start:
                    raise DownloadError(f"{path}: short read")
                stream.seek(start)
                stream.write(block)
        os.replace(part, target)
        return target


def column_chunks(footer_copy: Path, columns: tuple[str, ...], row_group: int | None) -> list[tuple[int, int]]:
    """Byte ranges of the wanted column chunks. ``a.b`` also selects everything nested below ``a.b``."""
    import duckdb  # Only reading Parquet needs it, so everything else here works without it.

    rows = duckdb.connect().execute(
        "select path_in_schema, row_group_id, coalesce(dictionary_page_offset, data_page_offset), total_compressed_size"
        " from parquet_metadata(?)", [str(footer_copy)]).fetchall()
    found: dict[str, list[tuple[int, int]]] = {name: [] for name in columns}
    for name, group, start, length in rows:
        dotted = name.replace(", ", ".")
        for column in columns:
            if (dotted + ".").startswith(column + ".") and row_group in (None, group):
                found[column].append((start, start + length))
    if missing := [name for name, chunks in found.items() if not chunks]:
        raise DownloadError(f"no such column or row group: {missing}")
    return [chunk for chunks in found.values() for chunk in chunks]


def merge_ranges(ranges: Iterable[tuple[int, int]], gap: int = MERGE_GAP) -> list[tuple[int, int]]:
    """Join overlapping and nearly adjacent ranges, so that fewer requests are needed."""
    merged: list[tuple[int, int]] = []
    for start, end in sorted(ranges):
        if merged and start - merged[-1][1] <= gap:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def open_dataset(source: Source, data: Path, fetch: Callable[[Source], dict[str, Any]] = hub_record) -> OpenDataset:
    """Ask the Hub whether the dataset is open, on every run, and return the handle that can download it."""
    record = fetch(source)
    require_open(source, record)
    folder = data / source.repo.replace("/", "__") / source.revision[:12]
    if not (note := folder / "access.json").exists():  # The day stays here. Results with it would differ between runs.
        write_json(note, {"repo": source.repo, "revision": source.revision, "gated": record["gated"],
                          "licence": source.licence, "accessed": datetime.now(UTC).date().isoformat()})
    files = {item["rfilename"]: RemoteFile(item["rfilename"], item.get("size") or 0,
                                           (item.get("lfs") or {}).get("sha256") or item.get("blobId") or "")
             for item in record.get("siblings", [])}
    return OpenDataset(source, folder, files)
