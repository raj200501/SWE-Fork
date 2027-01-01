# settingskit

Our small web apps keep their settings in a text file. This package reads it. Python 3.12, no dependencies.

    [server]
    port = 8080
    name = "Guest book # 1"   # shown at the top of every page

- Spaces around names and values do not matter, and `#` starts a comment.
- A value in double quotes keeps its spaces and can have a `#`. In there, `\"` stands for a quote and `\\` for a
  backslash.
- A list has commas between its items. Yes or no is written as yes, no, on, off, true or false.
- Whatever cannot be read is a `ConfigError`.

| Module | What it does |
|---|---|
| `parser.py` | text to sections: a dict of texts for every section |
| `writer.py` | sections back to text, with quotes only where they are needed |
| `convert.py` | texts to numbers, lists and so on |
| `server.py`, `logs.py` | the settings that an app works with |
| `startup.py` | the first line that an app writes to its log |
| `plugins.py` | the plugins that come with every app |
| `cli.py` | the commands below |

    python -m settingskit.cli data/app.conf show server
    python -m settingskit.cli data/app.conf startup
    python -m settingskit.cli data/app.conf format
    python -m settingskit.cli data/app.conf plugins

Run the tests with `python -m unittest`.
