"""The one error that callers have to handle."""


class ConfigError(ValueError):
    """Something in the settings is wrong. The message is for the person who wrote them."""
