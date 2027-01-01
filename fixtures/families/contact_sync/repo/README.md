# Addressbook

The contacts of our choir in one place. Python 3.12, no dependencies.

- `addressbook/models.py`: contacts, address books and the report of an import
- `addressbook/manual.py`: add somebody by hand
- `addressbook/cards.py`: import the contacts file of a phone
- `addressbook/search.py`: find people by name or email address
- `addressbook/birthdays.py`: the birthdays of a month, in calendar order
- `addressbook/mailing.py`: the recipients of our newsletter, and people from the To line of an email
- `addressbook/badges.py`: name badges for concerts
- `addressbook/cli.py`: try it with `python -m addressbook.cli data/phone.vcf find holm`

A contacts file has one block per person, from `BEGIN:VCARD` to `END:VCARD`. We read the name (`FN`), the email
address (`EMAIL`), the phone number (`TEL`) and the birthday (`BDAY`, for example `1988-03-09`). All other lines are
ignored. A block with neither a name nor an email address is skipped.

Run the tests with `python -m unittest`.
