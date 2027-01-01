# Accessdesk

The shared documents of our rowing club, and who may do what with them. Python 3.12, no dependencies.
The website is a separate project that calls the functions in this package.

| Module | What it does |
|---|---|
| `actions.py` | downloads or removes one document |
| `browse.py` | shows what is in a folder |
| `sharing.py` | shares a document, lists what others have shared |
| `permissions.py` | decides who may do what |
| `people.py`, `roles.py`, `documents.py`, `journal.py` | the parts of a desk |
| `desk.py` | keeps the parts together and loads them from a JSON file |
| `activity.py` | downloads per person, for the annual meeting |
| `errors.py` | what can go wrong |

A function for something that people do takes the desk and the login of the person who does it.

## Who may do what

- The owner of a document may do everything with it. Only the owner can share it.
- People with whom a document is shared may read it.
- For anything else, the role of the person needs the action: `read`, `download` or `remove`.
- Downloads and removals are written to the journal.

`data/club.json` is a small example. Run the tests with `python -m unittest`.
