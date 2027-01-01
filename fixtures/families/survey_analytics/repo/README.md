# Pollbook

Reads our staff surveys and works out the results. Python 3.12, no dependencies.

Everybody hands in one sheet per survey, so one sheet is one person. Nobody has to answer every question.

Our intranet calls the functions in these modules with a `Session`, which is a survey and the person who is looking at
it. It shows what they return exactly as it is.

- `pollbook/turnout.py`: sheets per department
- `pollbook/tally.py`: bars for a `choice` question
- `pollbook/freetext.py`: the most frequent answers to a `text` question
- `pollbook/overview.py`: the first page of a survey

`pollbook/loader.py` reads a survey from a JSON file, and `pollbook/invites.py` writes the mail that asks people to take
part.

Try it with `python -m pollbook.cli data/spring.json overview`. Run the tests with `python -m unittest`.
