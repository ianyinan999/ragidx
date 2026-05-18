# ragidx

Keyword index for local notes. The tool walks a notes directory, stores term frequencies in SQLite, and returns ranked matches for a query.

python ragidx.py build notes/ --db idx.db

Then query with `python ragidx.py query 'prompt bundle' --db idx.db --limit 5`.

The index is a single SQLite file that can be rebuilt at any time.

Requires Python 3.11 or newer and uses only the standard library.
