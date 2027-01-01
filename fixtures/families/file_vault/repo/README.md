# Vault

File storage for our design studio and its clients. Python 3.12, no dependencies.

- `vault/storage.py`: holds the files in memory and can load them from a JSON file
- `vault/files.py`: what people can do with a single file
- `vault/notes.py`: short notes, which are text files in the vault
- `vault/listing.py`: the page that shows a folder
- `vault/packing.py`: a whole folder as one archive
- `vault/usage.py`: how much room the folders take up
- `vault/display.py`: sizes and labels for the website
- `vault/paths.py`, `vault/errors.py`: what the other modules share

A path looks like `clients/rowan/brief.pdf`, and the top level is the empty text `""`. Folders are not stored: a folder
is there as long as it has a file in it. Where a function takes a folder and a name, the name can have folders in it too.

To look around:

```python
>>> from vault.listing import folder_page
>>> from vault.storage import load_vault
>>> folder_page(load_vault("data/sample.json"), "clients/rowan")
{'folders': ['photos'], 'files': ['brief.pdf']}
```

Run the tests with `python -m unittest`.
