"""Errors that callers may want to catch."""


class StockError(Exception):
    """Base class of our own errors."""


class UnknownItem(StockError):
    """The warehouse does not carry this item."""


class NotEnoughStock(StockError):
    """There are not enough units of an item."""
