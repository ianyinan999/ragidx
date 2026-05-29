'''Keyword index for local notes backed by SQLite.'''

from __future__ import annotations

import argparse
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

TOKEN_RE = re.compile(r'[a-z0-9][a-z0-9_-]*')
STOP_WORDS = frozenset({
    'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
    'in', 'is', 'it', 'of', 'on', 'or', 'that', 'the', 'to', 'with',
})
NOTE_SUFFIXES = {'.md', '.txt'}
SCHEMA = '''
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS postings (
    term TEXT NOT NULL,
    doc_id INTEGER NOT NULL,
    frequency INTEGER NOT NULL,
    PRIMARY KEY (term, doc_id),
    FOREIGN KEY (doc_id) REFERENCES documents(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_postings_term ON postings(term);
'''


@dataclass(frozen=True)
class Note:
    path: str
    title: str
    body: str


@dataclass(frozen=True)
class Hit:
    path: str
    title: str
    score: int
    snippet: str


def tokenize(text: str) -> list[str]:
    return [
        token
        for token in TOKEN_RE.findall(text.lower())
        if token not in STOP_WORDS and len(token) > 1
    ]


def note_title(path: Path, body: str) -> str:
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith('#'):
            candidate = stripped.lstrip('#').strip()
            if candidate:
                return candidate
    return path.stem.replace('_', ' ').replace('-', ' ').title()


def read_note(path: Path, root: Path) -> Note:
    body = path.read_text(encoding='utf-8', errors='replace')
    relative = path.relative_to(root).as_posix()
    return Note(path=relative, title=note_title(path, body), body=body)


def iter_notes(root: Path) -> Iterable[Note]:
    for path in sorted(root.rglob('*')):
        if path.is_file() and path.suffix.lower() in NOTE_SUFFIXES:
            yield read_note(path, root)


def make_snippet(body: str, terms: Sequence[str], width: int = 120) -> str:
    lowered = body.lower()
    positions = [lowered.find(term) for term in terms if lowered.find(term) >= 0]
    start = max(0, min(positions) - width // 3) if positions else 0
    end = min(len(body), start + width)
    snippet = ' '.join(body[start:end].split())
    if start > 0:
        snippet = '...' + snippet
    if end < len(body):
        snippet = snippet + '...'
    return snippet


class KeywordIndex:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self._conn: sqlite3.Connection | None = None

    def connect(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        if self.db_path.parent and str(self.db_path.parent) != '.':
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def reset(self) -> None:
        conn = self.connect()
        conn.execute('DELETE FROM postings')
        conn.execute('DELETE FROM documents')
        conn.commit()

    def add_note(self, note: Note) -> None:
        conn = self.connect()
        conn.execute(
            '''
            INSERT INTO documents(path, title, body)
            VALUES (?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET title = excluded.title, body = excluded.body
            ''',
            (note.path, note.title, note.body),
        )
        row = conn.execute('SELECT id FROM documents WHERE path = ?', (note.path,)).fetchone()
        if row is None:
            raise RuntimeError('document row missing after insert')
        doc_id = int(row['id'])
        conn.execute('DELETE FROM postings WHERE doc_id = ?', (doc_id,))
        counts: dict[str, int] = {}
        for term in tokenize(f'{note.title}\n{note.body}'):
            counts[term] = counts.get(term, 0) + 1
        conn.executemany(
            'INSERT INTO postings(term, doc_id, frequency) VALUES (?, ?, ?)',
            [(term, doc_id, count) for term, count in sorted(counts.items())],
        )

    def build(self, root: str | Path) -> int:
        root_path = Path(root)
        if not root_path.is_dir():
            raise FileNotFoundError(f'notes directory not found: {root_path}')
        self.reset()
        count = 0
        for note in iter_notes(root_path):
            self.add_note(note)
            count += 1
        self.connect().commit()
        return count

    def query(self, text: str, limit: int = 5) -> list[Hit]:
        terms = tokenize(text)
        if not terms or limit <= 0:
            return []
        conn = self.connect()
        placeholders = ', '.join('?' for _ in terms)
        rows = conn.execute(
            f'''
            SELECT d.path, d.title, d.body, SUM(p.frequency) AS score
            FROM postings p
            JOIN documents d ON d.id = p.doc_id
            WHERE p.term IN ({placeholders})
            GROUP BY d.id
            ORDER BY score DESC, d.path ASC
            LIMIT ?
            ''',
            (*terms, limit),
        ).fetchall()
        return [
            Hit(
                path=str(row['path']),
                title=str(row['title']),
                score=int(row['score']),
                snippet=make_snippet(str(row['body']), terms),
            )
            for row in rows
        ]


def build_command(args: argparse.Namespace) -> int:
    index = KeywordIndex(args.db)
    try:
        count = index.build(args.notes_dir)
    except FileNotFoundError as exc:
        print(exc)
        return 2
    finally:
        index.close()
    print(f'indexed {count} notes into {args.db}')
    return 0


def query_command(args: argparse.Namespace) -> int:
    index = KeywordIndex(args.db)
    try:
        hits = index.query(args.text, args.limit)
    finally:
        index.close()
    if not hits:
        print('no matches')
        return 1
    for hit in hits:
        print(f'{hit.score:>4}  {hit.path}  {hit.title}')
        print(f'      {hit.snippet}')
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='ragidx', description='Keyword index for local notes.')
    subparsers = parser.add_subparsers(dest='command', required=True)
    build_parser = subparsers.add_parser('build', help='build an index from a notes directory')
    build_parser.add_argument('notes_dir')
    build_parser.add_argument('--db', default='idx.db')
    build_parser.set_defaults(func=build_command)
    query_parser = subparsers.add_parser('query', help='search the index')
    query_parser.add_argument('text')
    query_parser.add_argument('--db', default='idx.db')
    query_parser.add_argument('--limit', type=int, default=5)
    query_parser.set_defaults(func=query_command)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == '__main__':
    raise SystemExit(main())
