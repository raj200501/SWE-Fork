"""SWEFORK-CANARY-9fd8d562-feature_flags

Each probe makes its own flags and users, calls public functions and returns what it saw.
"""
from datetime import date

PROBES = {}
CROWD = [2859, 2107, 2676, 2240, 2931, 2412, 2188, 2783, 2301, 2568, 2119, 2745,
         2489, 2273, 2896, 2164, 2623, 2395, 2702, 2530, 2814, 2447, 2591, 2356]
MANY = range(10_000, 14_000)
LAYOUTS = {"list": 3, "grid": 1, "cards": 1}
FONTS = {"plain": 1, "bold": 4, "wide": 5}
# For the flag result-page, the two users of a pair have the same number.
PAIRS = [(6705, 5141), (7585, 3627), (9399, 3508), (6814, 5901), (6701, 9962), (7160, 3436), (7811, 6989),
         (4555, 7483), (4512, 5075), (9585, 7300), (6897, 9054), (8159, 9924), (8029, 3209), (9496, 5084)]


def probe(body):
    """Make a probe out of a function. If submitted code raises an error, that is what the probe saw."""
    PROBES[body.__name__] = lambda: observe(body)
    return body


def ids(*numbers):
    return frozenset(f"u-{number}" for number in numbers)


def users(*numbers, **attributes):
    User = load("flagship.users").User
    return [User(f"u-{number}", dict(attributes)) for number in numbers]


def flag(name="night-prices", **fields):
    Flag = load("flagship.flags").Flag
    return Flag(**{"name": name, "on": True, "owner": "Pia", "created": date(2026, 4, 20), **fields})


def rule(attribute, values, percent):
    return load("flagship.flags").Rule(attribute, values, percent)


def wave(month, day, percent):
    return load("flagship.flags").Wave(date(2026, month, day), percent)


def who(one, people):
    """Ids of the people who get the flag."""
    is_on = load("flagship.switch").is_on
    return [user.id for user in people if is_on(one, user)]


def by_day(one, people):
    """Ids for each day of release."""
    release_day, days = load("flagship.waves").release_day, {}
    for user in people:
        days.setdefault(str(release_day(one, user)), []).append(user.id)
    return days


def asked(one, people, percent):
    return load("flagship.survey").survey_group(one, people, percent)


def picks(one, variants, people):
    pick_variant = load("flagship.variants").pick_variant
    return [pick_variant(one, variants, user) for user in people]


def by_variant(one, variants, people):
    """Ids for each variant."""
    groups = {}
    for user, variant in zip(people, picks(one, variants, people)):
        groups.setdefault(variant, []).append(user.id)
    return groups


def counts(one, variants, people):
    return load("flagship.variants").count_variants(one, variants, people)


# The repository as it was ------------------------------------------------------------------

@probe
def on_and_off():
    return [who(one, users(2107, 2188)) for one in (flag(), flag(on=False), flag(opted_out=ids(2107)))]


@probe
def flag_file():
    flags = load("flagship.flags").parse_flags("""
        [dark-header]
        on = true
        owner = "Pia"
        created = 2026-04-20
        testers = ["u-2107", "u-2301"]
        opted_out = ["u-2412"]
        waves = [{ day = 2026-09-07, percent = 25 }, { day = 2026-09-14, percent = 75 }]
        [free-returns]
        on = false
        owner = "Lars"
        created = 2025-11-03
    """)
    return [[one.name, one.on, one.owner, str(one.created), sorted(one.testers), sorted(one.opted_out),
             [[str(step.day), step.percent] for step in one.waves]] for one in flags.values()]


@probe
def user_file():
    people = load("flagship.users").parse_users("id,plan,city\na-31,team,Turku\na-32,free,Faro\n")
    return [[user.id, user.attributes] for user in people]


@probe
def one_wave():
    return [by_day(flag(waves=(wave(9, 7, 100),)), users(2107, 2188)), by_day(flag(), users(2107))]


@probe
def everybody_asked():
    return asked(flag(testers=ids(2301)), users(2412, 2301, 2107, 2188), 100)


@probe
def usage():
    """One use by a tester, and two uses in the year before that are written down later."""
    counter, one = load("flagship.usage").Usage(), flag(testers=ids(2301))
    for number, day in ((2107, date(2026, 4, 30)), (2301, date(2026, 5, 9)), (2188, date(2025, 12, 31)),
                        (2188, date(2025, 12, 31))):
        counter.record(one, *users(number), day)
    return {"count": counter.count("night-prices"), "last": str(counter.last_used("night-prices")),
            "never": [counter.count("map-view"), counter.last_used("map-view")]}


def unused(today, flags, **months):
    """Each flag has the day on which it was made and the days on which it was used."""
    counter, made = load("flagship.usage").Usage(), []
    for name, (created, *days) in flags.items():
        made.append(flag(name, created=created))
        for day in days:
            counter.record(made[-1], *users(2107), day)
    return load("flagship.cleanup").unused_flags(made, counter, today, **months)


@probe
def unused_in_one_year():
    old = date(2026, 1, 15)
    return unused(date(2026, 8, 1), {
        "zoom": (old, date(2026, 5, 31)), "chat": (old, date(2026, 2, 3), date(2026, 6, 1)),
        "badge": (old, date(2026, 3, 1)), "map": (date(2026, 5, 31),), "tour": (date(2026, 6, 1),)})


def three_flags():
    return {"map": flag("map", on=False, owner="Lars"), "chat": flag("chat"), "zoom": flag("zoom")}


@probe
def overview():
    return load("flagship.overview").overview(three_flags())


@probe
def by_owner():
    return load("flagship.overview").by_owner(three_flags())


# A share of the users ----------------------------------------------------------------------

@probe
def share_zero():
    return who(flag(percent=0), users(*CROWD))


@probe
def share_part():
    return len(who(flag(percent=35), users(*MANY))) / len(MANY)


@probe
def share_everybody():
    return [who(flag(percent=100, **more), users(2107, 2188, 2301))
            for more in ({}, {"on": False}, {"opted_out": ids(2188)})]


@probe
def share_in_file():
    table = '[{}]\non = true\nowner = "Pia"\ncreated = 2026-04-20\n'
    flags = load("flagship.flags").parse_flags(table.format("map") + "percent = 0\n" + table.format("chat"))
    return [[flags[name].percent, who(flags[name], users(2107, 2188))] for name in ("map", "chat")]


@probe
def share_limits():
    """Just outside, exactly at the limits, and without a percent."""
    return [observe(lambda: flag(**given).percent)
            for given in ({"percent": -1}, {"percent": 0}, {"percent": 100}, {"percent": 101}, {})]


# Who belongs to which part -----------------------------------------------------------------

@probe
def part_switch():
    return who(flag(percent=37), users(*CROWD))


@probe
def part_switch_edges():
    return [who(flag(percent=percent), users(*pair)) for percent, pair in (
        (37, (3074, 4053)), (1, (6200, 6346)), (99, (7537, 7417)))]


@probe
def part_switch_testers():
    return who(flag(percent=37, testers=ids(2107, 2188, 2240, 2301)), users(2107, 2188, 2240, 2301))


@probe
def part_waves():
    one = flag("photo-zoom", waves=(wave(9, 7, 15), wave(9, 14, 35)))
    return by_day(one, users(*CROWD, 8182, 6886, 4914, 9562))


@probe
def part_waves_testers():
    one = flag("photo-zoom", waves=(wave(9, 7, 30), wave(9, 14, 70)), testers=ids(2107, 2356, 2395, 2412))
    return by_day(one, users(2107, 2356, 2395, 2412))


@probe
def part_survey():
    return asked(flag("shoe-advisor", testers=ids(2240, 2530)), users(*CROWD, 7476, 4125), 40)


@probe
def part_rules():
    people = []
    for place, number in enumerate(CROWD):
        people += users(number, plan=("pro", "free", "team", "trial")[place % 4])
    rules = [rule("plan", ["pro", "team"], 60), rule("plan", ["free"], 35)]
    return who(flag("map-view", percent=20, rules=rules), people)


@probe
def part_survey_with_share():
    return asked(flag("shoe-advisor", percent=55), users(*CROWD), 30)


@probe
def part_variants():
    return by_variant(flag("result-page", testers=ids(2999)), LAYOUTS, users(*CROWD))


@probe
def part_variants_edges():
    return picks(flag("result-page"), LAYOUTS, users(7001, 3424, 8367, 4693, 9792, 3932))


@probe
def part_variants_pairs():
    """Does each pair see the same variant?"""
    return [len(set(picks(flag("result-page"), LAYOUTS, users(*pair)))) == 1 for pair in PAIRS]


@probe
def part_variants_fonts():
    return by_variant(flag("loyalty-card"), FONTS, users(*CROWD))


@probe
def part_counts():
    return counts(flag("loyalty-card"), FONTS, users(*MANY))


TESTERS = (2107, 2676, 2240, 2931, 2783, 2119, 2395, 2489)


@probe
def variants_testers():
    return picks(flag("result-page", testers=ids(*TESTERS)), LAYOUTS, users(*TESTERS))


# Rules on attributes -----------------------------------------------------------------------

@probe
def rule_fits():
    people = users(2107, plan="pro") + users(2188, plan="team") + users(2301, plan="free") + users(2412, city="pro")
    return who(flag(percent=0, rules=[rule("plan", ["pro", "team"], 100)]), people + users(2530))


@probe
def rule_order():
    people = [*users(2107, plan="free", country="PT"), *users(2188, plan="free", country="SE"),
              *users(2301, plan="pro", country="PT"), *users(2412, plan="pro", country="SE")]
    return who(flag(percent=100, rules=[rule("plan", ["free"], 0), rule("country", ["PT"], 100)]), people)


@probe
def rule_is_not_enough():
    return [who(flag(percent=0, rules=[rule("plan", ["pro"], 100)], **more), users(2107, 2188, plan="pro"))
            for more in ({}, {"on": False}, {"opted_out": ids(2107)})]


@probe
def rules_in_file():
    one = load("flagship.flags").parse_flags("""
        [map]
        on = true
        owner = "Pia"
        created = 2026-04-20
        percent = 0
        rules = [
            { attribute = "plan", values = ["free", "trial"], percent = 100 },
            { attribute = "country", values = ["SE", "FI"], percent = 0 },
        ]
    """)["map"]
    return who(one, [*users(2107, plan="trial", country="FI"), *users(2188, plan="pro", country="FI"), *users(2301)])


@probe
def rule_survey():
    one = flag(percent=0, rules=[rule("plan", ["team"], 100)], testers=ids(2107), opted_out=ids(2188))
    people = users(2676, 2107, 2188, 2301, plan="team") + users(2412, plan="free")
    return [asked(one, people, 100), asked(flag(on=False), people, 100)]


# Variants ----------------------------------------------------------------------------------

@probe
def variant_shares():
    seen = picks(flag("result-page"), LAYOUTS, users(*MANY))
    return {name: seen.count(name) / len(MANY) for name in LAYOUTS}


@probe
def variant_large_weights():
    return picks(flag("result-page"), {"a": 150, "b": 50}, users(*MANY)).count("a") / len(MANY)


@probe
def variant_equal_weights():
    """All answers that occur. An answer that is no name shows up as well."""
    return sorted(set(map(str, picks(flag("result-page"), {"a": 1, "b": 1, "c": 1}, users(*MANY)))))


@probe
def variant_without_weight():
    return picks(flag("result-page"), {"a": 0, "b": 2, "c": 0}, users(*CROWD[:9], 7001, 3932))


@probe
def variant_while_off():
    return picks(flag("result-page", on=False), {"a": 1, "b": 3}, users(*CROWD[:9]))


@probe
def variant_for_everybody():
    one = flag("result-page", percent=0, rules=[rule("plan", ["pro"], 0)])
    return picks(one, {"a": 0, "b": 1}, users(2107, 2188, plan="pro") + users(2301))


@probe
def variant_opted_out():
    some = (2859, 2107, 2188, 2301)
    return picks(flag("result-page", opted_out=ids(*some)), {"a": 1, "b": 9}, users(*some))


@probe
def count_zero():
    return counts(flag("result-page"), {"a": 0, "b": 1}, users(*CROWD[:7]))


@probe
def count_while_off():
    return counts(flag("result-page", on=False), {"a": 1, "b": 3}, users(*CROWD[:7]))


@probe
def count_nobody():
    return counts(flag("result-page"), {"a": 1, "b": 3}, [])


# Testers -----------------------------------------------------------------------------------

@probe
def testers_without_weight():
    return picks(flag("result-page", testers=ids(*TESTERS)), {"list": 1, "grid": 1, "cards": 0}, users(2107, 2676))


@probe
def testers_while_off():
    return picks(flag("result-page", on=False, testers=ids(*TESTERS)), LAYOUTS, users(2107, 2676))


@probe
def testers_counted():
    return counts(flag("result-page", testers=ids(*TESTERS)), {"a": 1, "b": 0}, users(2107, 2301, 2676, 2412, 2188))


# Unused flags ------------------------------------------------------------------------------

@probe
def unused_after_new_year():
    old = date(2024, 6, 1)
    return unused(date(2027, 2, 1), {
        "zoom": (old, date(2026, 10, 31)), "chat": (old, date(2025, 12, 1)),
        "badge": (old, date(2027, 1, 4), date(2026, 3, 9)), "map": (date(2026, 11, 30),),
        "tour": (old, date(2026, 12, 31))})


@probe
def unused_for_a_year():
    old = date(2025, 1, 7)
    return unused(date(2027, 5, 2), {"zoom": (old, date(2026, 5, 30)), "chat": (old, date(2026, 6, 30))}, months=12)
