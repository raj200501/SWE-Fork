"""The question that the shop asks on every page: does this user get the flag?"""
from flagship.flags import Flag
from flagship.numbering import user_number
from flagship.users import User


def is_on(flag: Flag, user: User) -> bool:
    """True if the flag is on and the user is in its share of the users. People who opted out never get it."""
    if not flag.on or user.id in flag.opted_out:
        return False
    number = user_number(flag.name, user.id)
    for rule in flag.rules:
        if user.attributes.get(rule.attribute) in rule.values and number < rule.percent:
            return True
    return number < flag.percent
