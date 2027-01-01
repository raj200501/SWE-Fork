"""Releases in waves: one group of users after the other gets a flag."""
from datetime import date

from flagship.flags import Flag
from flagship.users import User


def release_day(flag: Flag, user: User) -> date | None:
    """The day of this user's wave, or None if the waves do not reach everybody and this user is left over."""
    place = int(user.id[-2:])  # The last two digits of the id decide.
    for wave in flag.waves:
        if place < wave.percent:
            return wave.day
        place -= wave.percent
    return None
