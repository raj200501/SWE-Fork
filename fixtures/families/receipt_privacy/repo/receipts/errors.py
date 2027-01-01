"""Errors that the website turns into a friendly page."""


class ShopError(Exception):
    """Base class of all errors below."""


class OrderNotFound(ShopError):
    """There is no order with this number."""


class AccountNotFound(ShopError):
    """There is no account with this id."""


class NotPaid(ShopError):
    """This is only possible once the order is paid."""
