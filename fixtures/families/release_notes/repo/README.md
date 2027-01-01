# What is new in our wiki server

Everybody in the team writes their changes into `data/changes.txt`, and this package turns that
file into what people get to read. Python 3.12, no dependencies.

For people outside the company:

- `changelog/window.py`: the "What's new" window that opens in the wiki after an update
- `changelog/forum.py`: our post in the user forum
- `changelog/website.py`: the page about a version on our website

Only for us:

- `changelog/overview.py`: the table for our Monday meeting

And what these are built on:

- `changelog/model.py`: versions, their changes, and advisories
- `changelog/parser.py`: reads the file
- `changelog/versions.py`: puts versions in order
- `changelog/style.py`: how we write versions and dates

## The file

A version starts with a line like `== 1.9 2026-04-07 ==`. Below it there is one line per change:

    kind | visibility | ticket | component | author | text

A public security entry has two more columns as soon as there is an advisory for it: the id of the
advisory and the day on which its page goes online. Everybody may know the id right away. The page
with the details comes later, so that people have time to update.

Run the tests with `python -m unittest`.
