# pagekit

Turns the text files of our computer club into a website. Python 3.12, nothing to install.

- `models.py`: what a page and a comment are
- `loader.py`: reads the page files in a folder and the comments in `comments.json`
- `markup.py` and `render.py`: HTML for the text of a page
- `slugs.py`: file names, and ids for headings
- `footer.py`: the last line of every page
- `overview.py`: the list of all pages on our start page
- `mail.py`: the monthly mail to our members, which is plain text
- `teaser.py` and `dates.py`: small helpers
- `cli.py`: have a look at the results with `python -m pagekit.cli pages overview`

## Page files

A page file starts with its title, author, date and summary, one per line. After an empty line comes the text:

- There is an empty line between two blocks.
- `## ` starts a heading and `### ` a smaller one. Every heading gets an id, so that people can link to it.
- Words between two stars are emphasized.

Comments have no markup at all, they are just words.

File names and ids only have small letters, digits and dashes. Letters lose their accents.

Run the tests with `python -m unittest`.
