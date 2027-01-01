"""The question that the shop asks on every page: does this user get the flag?"""
from flagship.flags import Flag
from flagship.users import User


def is_on(flag: Flag, user: User) -> bool:
    """True if the flag is on. People who opted out never get it."""
    return flag.on and user.id not in flag.opted_out
