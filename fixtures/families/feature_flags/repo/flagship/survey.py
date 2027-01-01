"""Feedback: we ask some of the users what they think of a flag."""
import random
from collections.abc import Iterable

from flagship.flags import Flag
from flagship.users import User


def survey_group(flag: Flag, users: Iterable[User], percent: int) -> list[str]:
    """Sorted ids of the people to ask: ``percent`` of our users, but never the testers."""
    people = [user.id for user in users if user.id not in flag.testers]
    return sorted(random.sample(people, round(len(people) * percent / 100)))
