import tempfile
import unittest
from pathlib import Path

import ragidx


class EmptyQueryTest(unittest.TestCase):
    def test_empty_query_returns_no_hits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            notes = root / 'notes'
            notes.mkdir()
            (notes / 'one.md').write_text('# One\n\nPrompt bundle notes.\n', encoding='utf-8')
            index = ragidx.KeywordIndex(root / 'idx.db')
            try:
                index.build(notes)
                self.assertEqual(index.query(''), [])
                self.assertEqual(index.query('the and'), [])
            finally:
                index.close()


if __name__ == '__main__':
    unittest.main()
