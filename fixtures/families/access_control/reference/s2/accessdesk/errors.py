"""What can go wrong. The website shows a page for each of these."""


class AccessError(Exception):
    """Base class of all errors in this package."""


class UnknownPerson(AccessError):
    """Nobody has this login."""


class UnknownDocument(AccessError):
    """No document has this number."""


class PermissionDenied(AccessError):
    """The person may not do this with the document."""


class AccountSuspended(AccessError):
    """The person is suspended and may not do anything at all."""
