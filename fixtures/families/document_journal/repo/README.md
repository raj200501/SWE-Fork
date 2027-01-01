# Draftroom

Draftroom holds the texts of our walking guides while we write them. Python 3.12, nothing to install. The editor itself
is a separate program that calls the functions in this package.

A project has many documents. Each document has an `id` that never changes, a `title` and a list of `lines`. Lines are
counted from 1, and the title is not one of them. Some lines have a special meaning:

- `[[What to pack]]` anywhere in a line is a link to the document with that title
- a line that begins with `TODO ` is an open point
- a line that begins with `# ` is a heading

What you find in `draftroom/`:

- `document.py`, `project.py`: documents, and projects that are loaded from a file
- `editing.py`: changing the text
- `renaming.py`: new titles
- `cleanup.py`: repairs after pasting text from elsewhere
- `todo.py`: open points
- `outline.py`: headings
- `stats.py`: number of words and reading time
- `journal.py`, `undo.py`: the journal, and taking back the last change in it

`data/lake.txt` is a small project to try things with. A line like `=== ridge` starts the document with that id, and the
line after it is the title. The word `published` after the id means that the text is already on our website.

Run the tests with `python -m unittest`.
