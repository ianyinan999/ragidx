'''Keyword index for local notes backed by SQLite.'''

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

TOKEN_RE = re.compile(r'[a-z0-9][a-z0-9_-]*')
STOP_WORDS = frozenset({
    'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
    'in', 'is', 'it', 'of', 'on', 'or', 'that', 'the', 'to', 'with',
})
NOTE_SUFFIXES = {'.md', '.txt'}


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
