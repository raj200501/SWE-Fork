# Slots

The lesson calendar of a small online music school. Python 3.12, no dependencies.

Our teachers live in different countries, and so do their students. Lessons come in from a form on our website,
with the offset of the student's browser. Every `datetime` in here has an offset.

- `slots/models.py`: teachers and bookings
- `slots/schedule.py`: who is booked when
- `slots/zones.py`: the places where our teachers live, and their clocks
- `slots/agenda.py`: the coming lessons of a teacher as text
- `slots/payroll.py`: how many hours a teacher taught in a month
- `slots/durations.py`: lengths of time as text
- `slots/files.py`: reads a file like `data/school.json`

Run the tests with `python -m unittest`.
