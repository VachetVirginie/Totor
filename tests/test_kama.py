import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audio import resolve_voice, narration_prompt, mix_audio
from generate import generate_collections, demo_audio
from kama import generate_kama_story
from publishing import build_site, ITUNES


class KamaTests(unittest.TestCase):
    def test_collection_selection_preserves_existing_pair_and_adds_all(self):
        import generate
        for choice, expected in [('both', ['hector', 'mythes']), ('all', ['hector', 'mythes', 'kama']), ('kama', ['kama'])]:
            with patch.object(generate, 'generate_episode') as create:
                generate_collections(choice, 'Français', 'one-run')
                self.assertEqual([call.args[0] for call in create.call_args_list], expected)

    def test_own_voice_and_preschool_direction_do_not_change_hector(self):
        with patch.dict(os.environ, {'GEMINI_VOICE': 'Charon', 'GEMINI_KAMA_VOICE': ''}):
            self.assertEqual(resolve_voice('Français', 'kama'), ('Puck', 'fr-FR'))
            self.assertEqual(resolve_voice('Français', 'hector'), ('Charon', 'fr-FR'))
        prompt = narration_prompt('Une petite aventure.', 'fr-FR', 'kama')
        self.assertIn('deux à cinq', prompt)
        self.assertIn('Mia est sa chienne shiba', prompt)
        self.assertNotIn('deux mamans', prompt)
        self.assertNotIn('Tu incarnes Hector', prompt)
        self.assertTrue(prompt.endswith('Une petite aventure.'))

    def test_generated_story_uses_its_own_brief_and_rejects_long_text(self):
        from google import genai
        data = dict(titre='Kama et les nuages', description='Une aventure.', objet='une chaussette', problematique='attendre', texte='Petit nuage. ' * 110)
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'offline-test'}), patch.object(genai, 'Client') as client:
            request = client.return_value.__enter__.return_value.models.generate_content
            too_long = dict(data, texte='Petit nuage. ' * 200)
            request.side_effect = [SimpleNamespace(text=json.dumps(too_long)), SimpleNamespace(text=json.dumps(data))]
            self.assertEqual(generate_kama_story(3, [], 'Français')['titre'], data['titre'])
            self.assertEqual(request.call_count, 2)
            prompt = request.call_args.kwargs['contents']
            self.assertIn('Mia est une chienne shiba', prompt)
            self.assertIn('Hijo est un chat entièrement noir', prompt)
            self.assertNotIn('ses deux mamans', prompt)

    def test_kama_feed_has_its_own_audio_images_and_transcripts(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / 'kama'
            folder.mkdir()
            demo_audio(folder / 'ep_1.wav')
            Image.new('RGB', (16, 16), 'red').save(folder / 'ep_1-illustration.jpg')
            ep = dict(number=1, titre='Le petit rhume', description='Atchoum ! Une aventure.', texte='Kama reste à la maison.', audio='ep_1.wav', duration=1, language='fr-FR', pub_date='Sun, 13 Dec 2026 10:00:00 +0000', image='ep_1-illustration.jpg')
            (folder / 'ep_1.json').write_text(json.dumps(ep))
            (folder / 'ep_1.txt').write_text(ep['texte'])
            out = root / 'site'
            build_site(root, out, 'https://example.org/Totor', 'contact@example.org')
            rss = ET.parse(out / 'kama/feed.xml')
            self.assertEqual(rss.findtext('./channel/title'), 'Kama — Les petites grandes aventures')
            self.assertEqual(rss.findtext('./channel/item/guid'), 'https://example.org/Totor/kama/episodes/ep_1.wav')
            self.assertEqual(rss.find('./channel/item/{' + ITUNES + '}image').get('href'), 'https://example.org/Totor/kama/episodes/ep_1-illustration.jpg')
            self.assertEqual(ET.parse(out / 'feed.xml').findall('./channel/item'), [])
            self.assertEqual(ET.parse(out / 'mythes/feed.xml').findall('./channel/item'), [])
            page = (out / 'kama/episode-1.html').read_text()
            self.assertIn('Transcription', page)
            self.assertIn(ep['description'], page)
            self.assertTrue((out / 'kama/episodes/ep_1.txt').exists())
            self.assertIn('kama/episode-1.html', (out / 'index.html').read_text())

    def test_short_jingle_never_covers_kamas_last_words(self):
        from pydub.generators import Sine
        narration = Sine(440).to_audio_segment(duration=12000)
        jingle = Sine(880).to_audio_segment(duration=5000)
        result = mix_audio(narration, jingle, intro_ms=5000, outro_ms=3000)
        self.assertEqual(len(result), 22000)
        self.assertEqual(result[5000:17000].raw_data, narration.raw_data)
        self.assertEqual(result[17000:19000].rms, 0)
        self.assertGreater(result[19000:].rms, 0)
