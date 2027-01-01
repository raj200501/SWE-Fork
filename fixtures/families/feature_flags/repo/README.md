# Flagship

Feature flags for our shop: who gets what, and which flags can go. Python 3.12, no dependencies.

- `flagship/flags.py`: what a flag is, and how we read flags from TOML
- `flagship/users.py`: users and what we know about them, read from CSV
- `flagship/switch.py`: does this user get the flag?
- `flagship/waves.py`: releases in waves, one group of users after the other
- `flagship/survey.py`: asks some of the users what they think of a flag
- `flagship/usage.py`: counts how often flags are used
- `flagship/cleanup.py`: finds flags that nobody has used for some months
- `flagship/overview.py`: the flags as text for the team page

`python -m flagship data/flags.toml` prints the overview. Run the tests with `python -m unittest`.

A flag can have two lists of user ids. The `testers` try it out for us, so their clicks are not counted and they are not
asked for feedback. People who `opted_out` never get the flag.

The cleanup looks at calendar months and not at days: on any day in May, a flag that was last used in March has been
unused for two months.
