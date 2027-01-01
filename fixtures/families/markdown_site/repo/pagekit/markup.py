"""Splits the text of a page into its blocks."""
from __future__ import annotations

import re
from dataclasses import dataclass

EMPHASIS = re.compile(r"\*([^*]+)\*")


@dataclass(frozen=True)
class Block:
    text: str
    level: int = 0  # 2 or 3 for a heading, 0 for a paragraph.


def split_blocks(text: str) -> list[Block]:
    blocks = []
    for chunk in re.split(r"\n\s*\n", text.strip()):
        words = " ".join(chunk.split())
        mark, _, rest = words.partition(" ")
        if mark in ("##", "###"):
            blocks.append(Block(rest, len(mark)))
        elif words:
            blocks.append(Block(words))
    return blocks
