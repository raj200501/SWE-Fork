# notify

Messages for the residents of our housing co-op at Tallow Lane. Needs Python 3.12 and nothing else.

A `Notice` is what we want to say. It has a topic and a level. Functions that send something put a `Delivery` on the
`Outbox`, and a job on our server hands it over to the provider of that channel. Nothing in here uses the network or
looks at the clock: the time is always an argument, and it is local time.

- `notify/notices.py`: notices, topics and levels
- `notify/people.py`: residents, and how to load them from a file
- `notify/preferences.py`: topics that somebody has opted out of, and their quiet hours
- `notify/settings.py`: the settings page of our app, where people choose both
- `notify/outbox.py`: deliveries and the outbox
- `notify/push.py`: push messages to our app
- `notify/bookings.py`: bookings of the laundry room, the workshop and the guest flat
- `notify/screens.py`: the screens in the entrance halls
- `notify/summary.py`: numbers for the office

To try it out:

```python
from datetime import datetime

from notify.notices import Notice
from notify.outbox import Outbox
from notify.people import load_people
from notify.push import send_push

people, outbox = load_people("data/residents.json"), Outbox()
send_push(outbox, people["piotr"], Notice("repairs", "Lift stuck", "We are on it."), datetime(2026, 4, 1, 18, 30))
print(outbox.sent)
```

Tests: `python -m unittest`
