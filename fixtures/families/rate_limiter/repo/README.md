# Gatekeeper

Decides which requests to our API are let through. Python 3.12, nothing to install.

Gatekeeper never looks at the clock. Every request brings its own time, and requests are handed over
in the order in which they came in.

| Module | Contents |
|---|---|
| `request.py` | a request, with everything the limits need to know |
| `limits.py` | `Limit` and `Decision` |
| `overall.py` | the basic limit for all routes together |
| `login.py` | the limit on wrong passwords |
| `slots.py` | the limit on long requests that run at the same time |
| `headers.py` | response headers for a decision |
| `usage.py` | usage report, hour by hour |
| `traffic.py` | reads requests from a CSV file |
| `clock.py` | helpers for times |

Look at the requests in a file:

    python -m gatekeeper.cli data/traffic.csv usage lakeside
    python -m gatekeeper.cli data/traffic.csv replay 3/minute

Run the tests with `python -m unittest`.
