"""What the user tries out, with the users and flags in the data folder of the project."""
from datetime import date

EDITOR = '[new-editor]\non = true\nowner = "Ines"\ncreated = 2026-01-12\n'
TEAM_ONLY = 'percent = 0\nrules = [{ attribute = "plan", values = ["team"], percent = 100 }]\n'


def data(name):
    with open(f"{WORKSPACE}/data/{name}", encoding="utf-8") as file:
        return file.read()


def flag(name):
    return load("flagship.flags").parse_flags(data("flags.toml"))[name]


def users(*ids):
    """These users, or everybody in the users file."""
    return [user for user in load("flagship.users").parse_users(data("users.csv")) if not ids or user.id in ids]


def editor_with(lines):
    """Who gets the new editor if these lines are added to it in the flags file."""
    editor = load("flagship.flags").parse_flags(EDITOR + lines)["new-editor"]
    return [user.id for user in users() if load("flagship.switch").is_on(editor, user)]


def button(variants, *ids):
    """Which version of the button these users see."""
    pick_variant = load("flagship.variants").pick_variant
    return [pick_variant(flag("checkout-button"), variants, user) for user in users(*ids)]


def unused_in_february():
    banner, editor = flag("old-banner"), flag("new-editor")
    usage = load("flagship.usage").Usage()
    for one, day in ((banner, date(2025, 9, 8)), (banner, date(2025, 10, 21)), (editor, date(2026, 2, 24))):
        usage.record(one, *users("u-1005"), day)
    return load("flagship.cleanup").unused_flags([banner, editor], usage, date(2026, 2, 26))


PROBES = {
    "nobody": lambda: observe(editor_with, "percent = 0\n"),
    "phone_app": lambda: observe(editor_with, "percent = 30\n"),
    "team_only": lambda: observe(editor_with, TEAM_ONLY),
    "all_green": lambda: observe(button, {"grey": 0, "green": 1}, "u-1005", "u-1018", "u-1022"),
    "tester": lambda: observe(button, {"grey": 3, "green": 1, "blue": 0}, "u-1061"),
    "unused": lambda: observe(unused_in_february),
}
