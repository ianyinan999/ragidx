import tempfile
import unittest
from pathlib import Path

import ragidx


class TokenizeTest(unittest.TestCase):
    def test_filters_stop_words_and_short_tokens(self):
        self.assertEqual(ragidx.tokenize('The prompt bundle is ready'), ['prompt', 'bundle', 'ready'])

    def test_keeps_digits_and_hyphens(self):
        self.assertEqual(ragidx.tokenize('top-k 2024'), ['top-k', '2024'])


class TitleTest(unittest.TestCase):
    def test_uses_first_markdown_heading(self):
        path = Path('notes/prompt_bundles.md')
        self.assertEqual(ragidx.note_title(path, '# Prompt Bundles\n\nBody'), 'Prompt Bundles')

    def test_falls_back_to_stem(self):
        path = Path('notes/prompt_bundles.md')
        self.assertEqual(ragidx.note_title(path, 'Body without heading'), 'Prompt Bundles')


class IndexTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.notes = self.root / 'notes'
        self.notes.mkdir()
        (self.notes / 'alpha.md').write_text('# Alpha\n\nPrompt bundle alpha with alpha term.\n', encoding='utf-8')
        (self.notes / 'beta.txt').write_text('Beta note about prompt bundles.\n', encoding='utf-8')
        self.index = ragidx.KeywordIndex(self.root / 'idx.db')

    def tearDown(self):
        self.index.close()
        self.temp.cleanup()

    def test_build_counts_notes(self):
        self.assertEqual(self.index.build(self.notes), 2)

    def test_query_ranks_more_frequent_term_first(self):
        self.index.build(self.notes)
        hits = self.index.query('alpha', limit=5)
        self.assertEqual(hits[0].path, 'alpha.md')
        self.assertGreaterEqual(hits[0].score, 2)

    def test_query_returns_empty_for_stop_words(self):
        self.index.build(self.notes)
        self.assertEqual(self.index.query('the and'), [])

    def test_rebuild_is_idempotent(self):
        self.index.build(self.notes)
        self.index.build(self.notes)
        hits = self.index.query('prompt', limit=10)
        self.assertEqual(len(hits), 2)

    def test_missing_directory_raises(self):
        with self.assertRaises(FileNotFoundError):
            self.index.build(self.root / 'missing')


class CliTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.notes = self.root / 'notes'
        self.notes.mkdir()
        (self.notes / 'one.md').write_text('# One\n\nPrompt bundle notes.\n', encoding='utf-8')
        self.db = self.root / 'idx.db'

    def tearDown(self):
        self.temp.cleanup()

    def test_build_then_query(self):
        build_code = ragidx.main(['build', str(self.notes), '--db', str(self.db)])
        self.assertEqual(build_code, 0)
        query_code = ragidx.main(['query', 'prompt', '--db', str(self.db), '--limit', '3'])
        self.assertEqual(query_code, 0)

    def test_missing_notes_directory_exits_two(self):
        code = ragidx.main(['build', str(self.root / 'missing'), '--db', str(self.db)])
        self.assertEqual(code, 2)

    def test_unknown_query_exits_one(self):
        ragidx.main(['build', str(self.notes), '--db', str(self.db)])
        code = ragidx.main(['query', 'absent', '--db', str(self.db)])
        self.assertEqual(code, 1)


if __name__ == '__main__':
    unittest.main()
