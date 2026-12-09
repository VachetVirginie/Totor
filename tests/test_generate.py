import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from generate import build_site, demo_audio, history, ITUNES, split_text


class PodcastTests(unittest.TestCase):
    def test_utf8_chunks_round_trip(self):
        text = 'Éléphant rêve paisiblement. ' * 500
        chunks = split_text(text)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c.encode('utf-8')) <= 4500 for c in chunks))
        self.assertEqual(' '.join(chunks), ' '.join(text.split()))

    def test_invalid_text(self):
        for text in ('', 'é' * 3000):
            with self.assertRaises(ValueError):
                split_text(text)

    def test_feed_round_trip_and_html_escaping(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'episodes').mkdir()
            (root / 'assets').mkdir()
            for number in (1, 3):
                demo_audio(root / f'episodes/ep_{number}.wav')
                ep = dict(number=number, titre='<script> & la clé', texte='Un conte <doux> & calme.', description='Une accroche courte.', audio=f'ep_{number}.wav', duration=1, language='fr-FR', pub_date='Wed, 09 Dec 2026 07:00:00 +0000')
                (root / f'episodes/ep_{number}.json').write_text(json.dumps(ep))
            output = root / 'site'
            for _ in range(2):
                build_site(root, output, 'https://example.com/podcast', 'contact@example.com')
            rss = ET.parse(output / 'feed.xml')
            items = rss.findall('./channel/item')
            self.assertEqual(len(items), 2)
            self.assertEqual(items[0].find('description').text, 'Une accroche courte.')
            self.assertEqual(items[0].find(f'{{{ITUNES}}}episode').text, '3')
            self.assertEqual(rss.find(f'./channel/{{{ITUNES}}}owner/{{{ITUNES}}}email').text, 'contact@example.com')
            self.assertEqual(int(items[0].find('enclosure').get('length')), (output / 'episodes/ep_3.wav').stat().st_size)
            self.assertIn('&lt;script&gt;', (output / 'hector-braise/index.html').read_text())
            self.assertNotIn('<script>', (output / 'hector-braise/index.html').read_text())
            self.assertEqual(history(root)[0]['number'] + 1, 4)
            from html.parser import HTMLParser
            class AudioSources(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.sources = []
                def handle_starttag(self, tag, attrs):
                    if tag == 'audio':
                        self.sources.append(dict(attrs).get('src'))
            parser = AudioSources()
            parser.feed((output / 'hector-braise/index.html').read_text())
            self.assertEqual(parser.sources, ['../episodes/ep_3.wav', '../episodes/ep_1.wav'])
            for source in parser.sources:
                self.assertTrue((output / 'hector-braise' / source).is_file())


    def test_missing_cover_blocks_publication(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'episodes').mkdir()
            (root / 'assets').mkdir()
            # Le test ne dépend pas de Pillow : le contrôle manque avant son import.
            with self.assertRaises(ValueError):
                build_site(root, root / 'site', 'https://example.com', require_cover=True)


    def test_future_story_uses_the_knight_universe(self):
        import os
        from types import SimpleNamespace
        from unittest.mock import patch
        try:
            from google import genai
        except ImportError:
            self.skipTest('Installer requirements.txt pour le contrat SDK.')
        from generate import generate_story
        story = dict(titre='La cloche du courage', description='Une nouvelle quête au château.', compagnon='aucun', objet='une cloche', problematique='demander de l’aide', texte='Un pas. ' * 200)
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'offline-test', 'GEMINI_MODEL': ''}), patch.object(genai, 'Client') as client:
            request = client.return_value.__enter__.return_value.models.generate_content
            request.return_value = SimpleNamespace(text=json.dumps(story))
            result = generate_story(2, [], 'Français')
            prompt = request.call_args.kwargs['contents']
            self.assertEqual(request.call_args.kwargs['model'], 'gemini-3.5-flash-lite')
            self.assertEqual(result['titre'], story['titre'])
            self.assertIn('chevalier humain', prompt)
            self.assertIn('château de Clairétoile', prompt)
            self.assertIn('Pour cet épisode : Hector mène cette quête sans Braise.', prompt)


if __name__ == '__main__':
    unittest.main()
