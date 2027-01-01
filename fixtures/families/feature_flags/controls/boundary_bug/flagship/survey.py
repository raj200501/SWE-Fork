"""Feedback: we ask some of the users what they think of a flag."""
from collections.abc import Iterable

from flagship.flags import Flag
from flagship.numbering import user_number
from flagship.switch import is_on
from flagship.users import User


def survey_group(flag: Flag, users: Iterable[User], percent: int) -> list[str]:
    """Sorted ids of the people to ask: ``percent`` of our users, but never testers or people without the flag."""
    return sorted(user.id for user in users if user.id not in flag.testers and is_on(flag, user)
                  and user_number(flag.name, user.id) < percent)
