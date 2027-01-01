"""What the user tries out: the sample file of the repository with a few sections of their own."""
import warnings


def sample(**sections):
    with open(WORKSPACE + "/data/app.conf", encoding="utf-8") as handle:
        return load("settingskit.parser").parse(handle.read()) | sections


def database(**section):
    """The settings, or the error. Its text is only kept if it mentions one of the keys."""
    sections = sample(database={"url": "postgres://localhost/guests"} | section)
    try:
        found = load("settingskit.database").load_database(sections)
    except Exception as error:
        report = {"raised": type(error).__name__}
        if any(key in str(error) for key in section):
            report["text"] = str(error)
        return report
    return {"value": [found.url, found.pool_size, found.read_only, list(found.replicas)]}


def staging():
    server = load("settingskit.server").load_server(sample(**{"server@staging": {"port": "9000"}}), profile="staging")
    return [server.name, server.host, server.port]


def plugins(name, section):
    module = load("settingskit.plugins")
    return module.load_plugins(sample(**{"plugin." + name: section}), module.BUILT_IN)


def old_plugin():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        options = plugins("feed", {"skin": "dark"})["feed"]
    return {"skin": options.get("skin"), "warned": any("skin" in str(warning.message) for warning in caught)}


def formatted():
    sections = sample()
    sections["server"]["name"] = 'The "old" guest book'
    again = load("settingskit.parser").parse(load("settingskit.writer").to_text(sections))
    return again["server"]["name"]


PROBES = {
    "database": lambda: database(**{"pool-size": "12"}),
    "mistyped_key": lambda: database(**{"pool-sise": "20"}),
    "staging": lambda: observe(staging),
    "plugin_option": lambda: observe(lambda: plugins("search", {"max-hits": "50"})["search"]),
    "plugin_off": lambda: observe(lambda: sorted(plugins("search", {"enabled": "no"}))),
    "old_plugin": lambda: observe(old_plugin),
    "formatted": lambda: observe(formatted),
}
