"""SWEFORK-CANARY-1b235b56-config_loader

Each probe writes its own settings text, calls documented functions and returns what came out.
Environment variables are set before anything of the package is imported.
"""
import os
import warnings

TOPICS = {
    "server": ("load_server", ("name", "host", "port", "debug", "allowed_hosts")),
    "logs": ("load_logs", ("level", "path", "max_size")),
    "database": ("load_database", ("url", "pool_size", "read_only", "replicas")),
}


def attempt(call, *words):
    """What ``call`` returns, or its error. For a ConfigError also those ``words`` that the message contains."""
    try:
        return {"value": plain(call())}
    except load("settingskit.errors").ConfigError as error:
        return {"raised": "ConfigError", "names": [word for word in words if word in str(error)]}
    except Exception as error:
        return {"raised": type(error).__name__}


def parse(text):
    return load("settingskit.parser").parse(text)


def settings(topic, text, *words, **options):
    """All fields of one topic after reading ``text``."""
    loader, fields = TOPICS[topic]

    def call():
        loaded = getattr(load("settingskit." + topic), loader)(parse(text), **options)
        return {field: getattr(loaded, field) for field in fields}

    return attempt(call, *words)


def startup(text, **options):
    return attempt(lambda: load("settingskit.startup").startup_line(parse(text), **options))


# Plugins ----------------------------------------------------------------------------------

TIDES = ("tide-table", 3, {"station": "North pier", "days-ahead": 7, "metric": True})
BUOYS = ("buoys", 2, {"layer": "plain", "refresh": 30, "labels": False})
HORN = ("fog-horn", 3, {"volume": 6})
CAMERA = ("web-cam", 3, {"angle": 40})


def given(*rows):
    Plugin = load("settingskit.plugins").Plugin
    return [Plugin(name=name, api=api, options=dict(options)) for name, api, options in rows]


def plugins(text, *rows, words=()):
    """The options that ``load_plugins`` returns for plugins given as (name, api, options)."""
    return attempt(lambda: load("settingskit.plugins").load_plugins(parse(text), given(*rows)), *words)


def names(report):
    return sorted(report["value"]) if "value" in report else report


def twice():
    """First with options in the file, then with an empty file and the same plugins."""
    rows = given(TIDES, BUOYS)
    load_plugins = load("settingskit.plugins").load_plugins
    load_plugins(parse("[plugin.tide-table]\ndays-ahead = 3\n[plugin.buoys]\nlayer = night\n"), rows)
    return load_plugins(parse(""), rows)


def warned(text, *rows, words):
    """The options, and for each warning the word that it mentions (or its whole text)."""
    load("settingskit.plugins")  # What the import itself may say does not count.
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        report = plugins(text, *rows, words=words)
    said = [str(warning.message) for warning in caught]
    return report | {"warnings": sorted(next((word for word in words if word in line), line) for line in said)}


# Settings ---------------------------------------------------------------------------------

FERRY = """
[server]
name = Ferry times
host = 10.1.0.4
port = 7000
allowed-hosts = ferry.example.org

[log.file]
path = ferry.log
max-size = 5
"""

NIGHT = FERRY + """
[server@night]
port = 7100
allowed-hosts = night.example.org, late.example.org

[log@night]
level = debug

[log.file@night]
max-size = 99

[database]
url = postgres://10.1.0.9/ferry
pool-size = 8
"""


def environment():
    """One run of an app with some variables set. Three of them are for keys that the file does not have."""
    os.environ.update({
        "APP_SERVER_PORT": "7200", "APP_SERVER_ALLOWED_HOSTS": "pier.example.org, dock.example.org",
        "APP_LOG_LEVEL": "warning", "APP_LOG_FILE_PATH": "/var/log/pier.log",
        "APP_DATABASE_URL": "postgres://10.1.0.7/pier", "APP_DATABASE_READ_ONLY": "yes"})
    return {"server": settings("server", FERRY), "logs": settings("logs", FERRY), "startup": startup(FERRY),
            "database": settings("database", FERRY + "[database]\npool-size = 3\n")}


def bad_environment():
    os.environ["APP_SERVER_PORT"] = "70000"
    return settings("server", FERRY)


def unknown_keys():
    return {
        "server": settings("server", FERRY.replace("port =", "prot ="), "prot"),
        "logs": [settings("logs", FERRY + "[log]\nlevle = debug\n", "levle"),
                 settings("logs", FERRY.replace("max-size", "maxsize"), "maxsize"),
                 settings("logs", FERRY + "level = debug\n", "level")],  # A key of [log], but in [log.file].
        "database": settings("database", "[database]\nurl = postgres://10.1.0.9/ferry\nreadonly = yes\n", "readonly"),
    }


def profiles():
    return {
        "server": settings("server", NIGHT, profile="night"),
        "none": settings("server", NIGHT, profile=None),
        "logs": settings("logs", NIGHT, profile="night"),
        "startup": startup(NIGHT, profile="night"),
        "database": settings("database", NIGHT, profile="night"),
        "ignored": settings("database", NIGHT + "[database@night]\npoolsize = 2\n", profile=None),
        "only_in_profile": settings("database", "[database@night]\nurl = postgres://10.1.0.8/night\n", profile="night"),
        "wrong_name": settings("server", NIGHT, "nihgt", profile="nihgt"),
    }


def profile_and_environment():
    os.environ.update({"APP_SERVER_PORT": "7200", "APP_LOG_LEVEL": "error"})
    return {"server": settings("server", NIGHT, profile="night"), "logs": settings("logs", NIGHT, profile="night")}


def plugin_environment():
    """One key is in the file, one is missing in its section, and the fog horn has no section at all.

    None of the values is a yes or no, so a mistake in reading those does not look like one with the environment.
    """
    os.environ.update({"APP_PLUGIN_TIDE_TABLE_DAYS_AHEAD": "21", "APP_PLUGIN_TIDE_TABLE_STATION": "South pier",
                       "APP_PLUGIN_FOG_HORN_VOLUME": "8"})
    return plugins("[plugin.tide-table]\ndays-ahead = 14\n", TIDES, HORN)


def old_plugin_environment():
    os.environ["APP_PLUGIN_BUOYS_REFRESH"] = "5"
    return plugins("[plugin.buoys]\nrefresh = 45\nlayer = satellite\n", BUOYS)


def switch_environment():
    os.environ.update({"APP_PLUGIN_TIDE_TABLE_ENABLED": "no", "APP_PLUGIN_FOG_HORN_ENABLED": "yes"})
    return names(plugins("[plugin.tide-table]\nenabled = yes\n[plugin.fog-horn]\nenabled = no\n", TIDES, HORN))


def undeclared_environment():
    os.environ["APP_PLUGIN_BUOYS_COLOUR"] = "green"
    return warned("[plugin.buoys]\ncolour = red\n", BUOYS, words=["colour"])


# Writing ----------------------------------------------------------------------------------

PLAIN = {"prompt": "> ", "empty": "", "folder": "C:\\ferry", "old": "C:\\ferry # until May", "depth": "12"}
# The last one is special: with its quotes escaped wrongly, it can still be read, but as something else.
ODD = {"motto": 'Say "ahoy" twice', "folder": 'C:\\ferry\\"old" maps\\', "title": '"F\u00e4hre" # 7 ',
       "slogan": '"#1" on the lake'}


def by_the_readme(text):
    """Reads values the way the README describes the format, without the parser of the package.

    The README does not say what a backslash before any other letter means. The parser keeps both, so this does too.
    """
    values = {}
    for line in text.splitlines():
        key, equals, value = line.partition("=")
        value = value.strip()
        if not equals:
            continue
        if value.startswith('"'):
            kept, rest = "", iter(value[1:])
            for letter in rest:
                if letter == '"':
                    break
                follower = next(rest, "") if letter == "\\" else ""
                kept += follower if follower and follower in '"\\' else letter + follower
            after = "".join(rest).strip()
            value = kept if after[:1] in ("", "#") else {"cannot read": value}
        else:
            value = value.partition("#")[0].strip()
        values[key.strip()] = value
    return values


def to_text(sections):
    return load("settingskit.writer").to_text(sections)


PROBES = {
    # The repository as it was.
    "parser": lambda: {
        "plain": attempt(lambda: parse(
            '# harbour office\n\n[pier]  # the long one\nname=North pier\n  depth =  12   # metres\n'
            'sign = "  Mind the gap # please  "\nempty =\n\n[pier.lights]\non = yes')),
        "quotes": attempt(lambda: parse(
            '[tools]\nfolder = "C:\\\\ferry\\\\"\nsign = "\\"Mind\\" the gap"\nlogo = "boat.png"  # was "ship.png"\n'
            'separator = "\\\\"  # not "/"\n')),
        "nonsense": [attempt(lambda: parse(text), "line 3")
                     for text in ("[pier]\ndepth = 12\nname\n", '[pier]\n\nname = "North\n')]},
    "writer": lambda: {
        "text": attempt(lambda: to_text({
            "pier": {"name": "North pier", "sign": "Gap # 2"}, "pier.lights": {"on": "yes", "count": "12"}})),
        "values": attempt(lambda: by_the_readme(to_text({"pier": PLAIN})))},
    "server": lambda: {
        "values": [settings("server", FERRY.replace("port =", "debug = on\nport =")), settings("server", "")],
        "bad_port": [settings("server", f"[server]\nport = {port}\n") for port in ("0", "65536", "many")]},
    "logs": lambda: [settings("logs", FERRY), settings("logs", "[log]\nlevel = error\n")],
    "startup": lambda: startup(FERRY),
    "to_seconds": lambda: attempt(lambda: [load("settingskit.convert").to_seconds(text) for text in ("3m", "75")]),
    # The database section.
    "database": lambda: {
        "values": settings("database", (
            "[database]\nurl = postgres://10.1.0.9/ferry\npool-size = 12\nread-only = yes\n"
            "replicas = 10.1.0.10, 10.1.0.11\n")),
        "defaults": settings("database", "[database]\nurl = postgres://10.1.0.9/ferry\n"),
        "no_url": [settings("database", "[database]\npool-size = 12\n"), settings("database", FERRY)]},
    # Unknown keys and the environment.
    "environment": environment,
    "bad_environment": bad_environment,
    "unknown_keys": unknown_keys,
    # Profiles.
    "profiles": profiles,
    "profile_and_environment": profile_and_environment,
    "profile_unknown_key": lambda: settings(
        "database", NIGHT + "[database@night]\npoolsize = 2\n", "poolsize", profile="night"),
    # Plugins.
    "plugins": lambda: {
        "values": plugins(
            '[plugin.tide-table]\nstation = "Pier # 2"\ndays-ahead = 14\nmetric = off\n\n'
            '[plugin.buoys]\nlayer = 12\nlabels = yes\n', TIDES, BUOYS, HORN),
        "twice": attempt(twice),
        "bad_value": [plugins("[plugin.fog-horn]\nvolume = loud\n", HORN),
                      plugins("[plugin.buoys]\nlabels = some\n", BUOYS)]},
    "plugin_environment": plugin_environment,
    "old_plugin_environment": old_plugin_environment,
    "plugin_unknown_key": lambda: plugins(
        "[plugin.tide-table]\ndays-ahead = 14\nmetrik = no\n", TIDES, BUOYS, words=["metrik"]),
    "old_plugin_unknown_key": lambda: warned(
        "[plugin.buoys]\ncolour = red\nrefresh = 45\nzoom = 3\n", TIDES, BUOYS, words=["colour", "zoom"]),
    "undeclared_environment": undeclared_environment,
    "switched_off": lambda: names(plugins(
        "[plugin.buoys]\nenabled = no\nrefresh = 45\n[plugin.tide-table]\nenabled = yes\n[plugin.web-cam]\nenabled = off\n",
        TIDES, BUOYS, HORN, CAMERA)),
    "switch_environment": switch_environment,
    "absent_plugin": lambda: plugins("[plugin.radar]\nrange = 12\n[plugin.fog-horn]\nvolume = 9\n", HORN),
    # Values with quotes.
    "quotes": lambda: {
        "text": attempt(lambda: by_the_readme(to_text({"page": ODD}))),
        "again": attempt(lambda: parse(to_text({"page": ODD, "log": {"level": "info"}})))},
}
