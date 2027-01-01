"""The question that the shop asks on every page: does this user get the flag?"""
from flagship.flags import Flag
from flagship.numbering import user_number
from flagship.users import User


def _percent(flag: Flag, user: User) -> int:
    """The share that counts for this user. Testers always see what is new."""
    if user.id in flag.testers:
        return 100
    for rule in flag.rules:
        if user.attributes.get(rule.attribute) in rule.values:
            return rule.percent
    return flag.percent


def is_on(flag: Flag, user: User) -> bool:
    """True if the flag is on and the user is in its share of the users. People who opted out never get it."""
    if not flag.on or user.id in flag.opted_out:
        return False
    return user_number(flag.name, user.id) < _percent(flag, user)
