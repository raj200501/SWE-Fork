# Hookline

Hookline tells the computers of our customers what happens to their parcels. A customer registers an
endpoint, which is an address on their own server, and we send HTTP requests to it. Python 3.12, no
dependencies.

```python
from hookline.endpoints import load_registry
from hookline.ping import ping
from hookline.transport import FakeTransport

registry = load_registry("data/endpoints.json")
transport = FakeTransport(lambda url, headers, body: 503)  # Transport() sends real requests.
ping(transport, registry.get("lamps"))  # False
transport.sent[0].status  # 503
```

| Module | |
|---|---|
| `endpoints.py` | endpoints and the registry that holds them |
| `events.py` | what happened to a parcel |
| `payload.py` | JSON bodies |
| `transport.py` | sends requests and keeps a record of them in `sent` |
| `ping.py` | finds out whether an endpoint works |
| `onboarding.py` | adds new endpoints |
| `notices.py` | tells all endpoints something, such as planned maintenance |
| `archive.py` | copies the record to our own log server every night |
| `report.py` | numbers for the weekly meeting |

An endpoint accepts a request by answering with a status from 200 to 299. If nobody answers, the status is 0.

Run the tests with `python -m unittest`.
