# Design notes

The index is deliberately small and local.

## Storage

SQLite holds two tables. `documents` stores the note path, title, and body. `postings` stores one row per term and document with a frequency count. A term query joins the two tables and sums frequencies per document.

## Tokenization

Text is lowercased and split with a small regular expression that keeps digits and internal hyphens. A fixed stop-word set removes common glue words. This keeps the index useful for short note collections without a stemming dependency.

## Ranking

Matches are ranked by summed term frequency, then by path for stable output. Snippets are sliced around the first matched term and trimmed to one line.

## Limits

The tool does not stem, rank by document length, or update individual files. Rebuilding the database is fast enough for personal note directories.
