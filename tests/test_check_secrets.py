import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_secrets import inspect_files


class SecretScanTests(unittest.TestCase):
    def test_confidential_files_are_blocked(self):
        for path in ('.env', '.env.local', '.drafts/ep_1.json', '.venv-podcast/a', 'id.key', 'site/feed.xml'):
            self.assertTrue(inspect_files([(path, b'content')]), path)

    def test_example_with_empty_key_is_allowed(self):
        self.assertEqual(inspect_files([('.env.example', b'GEMINI_API_KEY=\n')]), [])

    def test_google_key_and_known_secret_are_blocked(self):
        google = b'AIza' + b'X' * 35
        self.assertTrue(inspect_files([('scripts/a.py', google)]))
        self.assertTrue(inspect_files([('docs/a.md', b'my-sensitive-value')], ['my-sensitive-value']))
