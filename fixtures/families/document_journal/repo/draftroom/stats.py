"""How long a text is."""
import math

from draftroom.document import Document

WORDS_PER_MINUTE = 180


def word_count(document: Document) -> int:
    """Number of words in the text. The title does not count."""
    return sum(len(line.split()) for line in document.lines[1:])


def reading_minutes(document: Document) -> int:
    """How long it takes to read the text, in full minutes, rounded up."""
    return math.ceil(word_count(document) / WORDS_PER_MINUTE)
