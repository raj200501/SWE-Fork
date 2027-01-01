"""Everything that can go wrong at the desk."""


class LendingError(Exception):
    """Base class. The text is meant for the person at the desk."""


class UnknownId(LendingError):
    """There is no book or no member with this id."""


class BookIsOut(LendingError):
    """Somebody else has the book."""


class RenewalRefused(LendingError):
    """The member has to bring the book back first."""
