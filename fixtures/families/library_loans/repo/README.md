# Lending

What the desk of our town library needs every day. Python 3.12, standard library only.

| Module | What is in it |
|---|---|
| `models.py` | books, members and loans |
| `opening.py` | on which days the library is open |
| `library.py` | everything together, and `read_library` for a JSON file |
| `shelf.py` | the overview that hangs next to the shelves |
| `reminders.py` | who should hear from us because a book is due soon |
| `waitlist.py` | who is waiting for which book |
| `pickup.py` | the slip in a returned book that somebody is waiting for |
| `labels.py` | labels for the spines |
| `errors.py` | everything that can go wrong at the desk |

`python -m lending data/sample.json 2026-03-11` prints the sheet for the morning of that day, and
`python -m unittest` runs the tests.

- No function looks at the clock. If the day matters, it is an argument, always a `datetime.date`.
- The waiting list is first come, first served. A request can have a last day (`needed_by`). When that day is
  over, the request is over as well.
- Some books are not ours but come from a partner library. Its name is in `partner`.
