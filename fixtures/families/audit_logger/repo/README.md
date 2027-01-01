# auditlog

The event log that all our services share. Python 3.12, no dependencies.

An event is a dict with `time`, `level`, `name` and `data`. `new_event(time, level, name, **data)` makes one.
A sink is anything with a method `write(event)`, so sinks can be put together as needed:

    archive = LevelFilter(ArchiveSink(file, settings), "info")
    archive.write(new_event(now, "warning", "hall.almost_full", hall=2, free_seats=4))

- `auditlog/event.py`: makes events and loads them from a file like `data/events.json`
- `auditlog/levels.py`: the five levels, and a filter to put in front of a sink
- `auditlog/settings.py`: the name of the service, and whether it runs in debug mode
- `auditlog/console.py`: short lines for people who are watching; `trace` events only in debug mode
- `auditlog/archive.py`: the files that we keep for years
- `auditlog/alerts.py`: messages for the chat of the people on call
- `auditlog/summary.py`: events per level on one day, for the morning mail
- `auditlog/replay.py`: shows old events again, `python -m auditlog.replay data/events.json`

Other programs read the archive, so its format has to stay the same. A line has five columns with tabs in between:
the number of the level (from 0 for `trace` to 4 for `critical`), time, service, name, and the data as JSON.

Run the tests with `python -m unittest`.
