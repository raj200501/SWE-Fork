"""How often does the benchmark's pattern occur in real, public coding-agent sessions?

Everything that runs here is deterministic: pinned datasets, fixed seeds, documented regular expressions and no call
to a language model. How often the expressions are wrong follows from stored answers, which three AI agents gave.
Downloaded text is data. It is matched against patterns and never executed or followed.
The two studies need one extra package, duckdb. The results of the audit need none.
"""
