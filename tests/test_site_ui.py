import json
from html.parser import HTMLParser
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from publishing import build_site
from generate import demo_audio


class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.targets = []
        self.links = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if 'data-copy-target' in attrs:
            self.targets.append(attrs['data-copy-target'])
        if tag in ('a', 'img', 'script', 'link', 'audio'):
            value = attrs.get('href') or attrs.get('src')
            if value:
                self.links.append(value)


class SiteUiTests(unittest.TestCase):
    def test_spotify_archive_contains_matching_editorial_assets_only(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / 'kama'
            folder.mkdir()
            demo_audio(folder / 'ep_1.wav')
            Image.new('RGB', (16, 16), 'red').save(folder / 'ep_1-illustration.jpg')
            ep = dict(number=1, titre='Kama <et> les nuages', description='Une idée & une aventure </textarea><script>!', texte='Le chat rêve.', audio='ep_1.wav', duration=1, language='fr-FR', pub_date='Sun, 13 Dec 2026 10:00:00 +0000', image='ep_1-illustration.jpg', secret_internal_note='Ne jamais exporter cet attribut')
            (folder / 'ep_1.json').write_text(json.dumps(ep))
            output = root / 'site'
            build_site(root, output, 'https://example.org/Totor')
            with zipfile.ZipFile(output / 'spotify/kama/episode-1.zip') as archive:
                self.assertEqual(set(archive.namelist()), {'audio.wav', 'miniature.jpg', 'titre.txt', 'description.txt', 'histoire.txt'})
                self.assertEqual(archive.read('audio.wav'), (folder / 'ep_1.wav').read_bytes())
                self.assertEqual(archive.read('description.txt').decode(), ep['description'])
                self.assertNotIn(ep['secret_internal_note'], str(archive.namelist()) + str(archive.read('histoire.txt')))
            page = (output / 'spotify/index.html').read_text()
            self.assertIn('https://example.org/Totor/kama/feed.xml', page)
            self.assertNotIn('</textarea><script>', page)
            self.assertIn('&lt;/textarea&gt;&lt;script&gt;', page)
            parser = Elements()
            parser.feed(page)
            self.assertEqual(len(parser.ids), len(set(parser.ids)))
            self.assertTrue(set(parser.targets) <= set(parser.ids))
            self.assertEqual((output / 'spotify/kama/episode-1-titre.txt').read_text(), ep['titre'])

    def test_generated_links_and_reader_work_without_javascript(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / 'episodes'
            folder.mkdir()
            demo_audio(folder / 'ep_1.wav')
            ep = dict(number=1, titre='Une petite quête', description='Une histoire.', texte='Voici le texte à lire.', audio='ep_1.wav', duration=1, language='fr-FR', pub_date='Sun, 13 Dec 2026 10:00:00 +0000')
            (folder / 'ep_1.json').write_text(json.dumps(ep))
            output = root / 'site'
            build_site(root, output, 'https://example.org/Totor')
            for path in output.rglob('*.html'):
                parser = Elements()
                parser.feed(path.read_text())
                for url in parser.links:
                    if url.startswith(('https:', '#')):
                        continue
                    target = (path.parent / url.split('#')[0].split('?')[0]).resolve()
                    # Les images de remplacement sont absentes dans cette fixture sans couverture.
                    if target.suffix != '.jpg':
                        self.assertTrue(target.is_file(), f'{path.name}: {url}')
            reader = (output / 'hector-braise/episode-1.html').read_text()
            self.assertIn(ep['texte'], reader)
            self.assertNotIn('autoplay', reader)
            self.assertIn('preload="metadata"', reader)
            self.assertIn('download', reader)
            self.assertIn('data-reader-tools hidden', reader)
