import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from myths import validate_catalog, select_myth, myth_story
from publishing import build_site
from generate import demo_audio


def story(identifier):
    return {'id':identifier,'title':'Le soleil curieux','tradition':'māorie',
            'source':{'label':'Référence externe','url':'https://example.org/source-privee'},
            'paragraphs':['Le soleil se promène doucement. '*12]*3}


class MythsTests(unittest.TestCase):
    def test_catalogue_is_reused_verbatim_without_source_links(self):
        catalog=validate_catalog([story('soleil')])
        result=myth_story(catalog,'a'*40,[])
        self.assertEqual(result['texte'],'\n\n'.join(story('soleil')['paragraphs']))
        self.assertEqual(result['catalog_id'],'soleil')
        self.assertEqual(result['catalog_commit'],'a'*40)
        self.assertNotIn('https://',json.dumps(result))
        self.assertNotIn('source',catalog[0])

    def test_unheard_myth_then_least_recent_are_selected(self):
        catalog=validate_catalog([story('a'),story('b'),story('c')])
        used=[dict(catalog_id='a',number=1),dict(catalog_id='b',number=2)]
        self.assertEqual(select_myth(catalog,used)['id'],'c')
        used.append(dict(catalog_id='c',number=3))
        self.assertEqual(select_myth(catalog,used)['id'],'a')

    def test_duplicate_or_url_in_spoken_text_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_catalog([story('a'),story('a')])
        linked=story('a');linked['paragraphs'][0]+=' https://example.com'
        with self.assertRaises(ValueError):
            validate_catalog([linked])

    def test_feeds_and_episode_pages_are_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'assets').mkdir()
            (root/'assets/jingle.mp3').write_bytes(b'quest-jingle')
            (root/'assets/jingle-mythes.mp3').write_bytes(b'myth-jingle')
            for folder,title in [('episodes','Une quête'),('mythes','Un mythe')]:
                target=root/folder;target.mkdir()
                demo_audio(target/'ep_1.wav')
                ep=dict(number=1,titre=title,description='Une aventure.',texte='Le monde rêve.',audio='ep_1.wav',duration=1,language='fr-FR',pub_date='Wed, 09 Dec 2026 07:00:00 +0000',source_url='https://example.org/source-privee')
                (target/'ep_1.json').write_text(json.dumps(ep))
            output=root/'site'
            build_site(root,output,'https://example.com/Totor','owner@example.com')
            self.assertEqual((output/'assets/jingle-mythes.mp3').read_bytes(),b'myth-jingle')
            self.assertEqual((output/'assets/jingle.mp3').read_bytes(),b'quest-jingle')
            quest=ET.parse(output/'feed.xml');myth=ET.parse(output/'mythes/feed.xml')
            self.assertEqual(len(quest.findall('./channel/item')),1)
            self.assertEqual(len(myth.findall('./channel/item')),1)
            self.assertIn('Une quête',quest.findtext('./channel/item/title'))
            self.assertNotIn('Un mythe',(output/'feed.xml').read_text())
            self.assertIn('/episodes/ep_1.wav',quest.find('./channel/item/guid').text)
            self.assertEqual(myth.find('./channel/item/guid').text,'https://example.com/Totor/mythes/episodes/ep_1.wav')
            self.assertTrue((output/'hector-braise/episode-1.html').exists())
            self.assertTrue((output/'mythes/episode-1.html').exists())
            self.assertIn('Une aventure.',(output/'mythes/index.html').read_text())
            self.assertIn('Une aventure.',(output/'index.html').read_text())
            self.assertNotIn('example.org/source-privee',(output/'mythes/episode-1.html').read_text())
            self.assertNotIn('example.org/source-privee',(output/'mythes/feed.xml').read_text())

    def test_pair_order_and_completed_batch_is_not_regenerated(self):
        import generate
        with patch.object(generate,'generate_episode') as create:
            generate.generate_collections('both','Français','same-run')
            self.assertEqual([call.args[0] for call in create.call_args_list],['hector','mythes'])
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'episodes').mkdir()
            ep=dict(number=2,titre='Déjà prêt',audio='ep_2.mp3',batch_id='same-run')
            (root/'episodes/ep_2.json').write_text(json.dumps(ep))
            with patch.object(generate,'ROOT',root),patch.object(generate,'prepare_voice') as prepare:
                self.assertEqual(generate.generate_episode('hector','Français','same-run')['number'],2)
                prepare.assert_not_called()

    def test_episode_card_and_metadata_are_saved(self):
        from PIL import Image
        from episode_images import ensure_episode_images
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'episodes').mkdir()
            ep=dict(number=1,titre='Le ruban disparu',audio='ep_1.mp3',texte='Un conte.')
            (root/'episodes/ep_1.json').write_text(json.dumps(ep))
            ensure_episode_images(root)
            result=json.loads((root/'episodes/ep_1.json').read_text())
            self.assertEqual(result['image'],'ep_1.jpg')
            self.assertTrue(result['description'])
            with Image.open(root/'episodes/ep_1.jpg') as image:
                self.assertEqual(image.size,(1600,1600))
                self.assertEqual(image.mode,'RGB')


    def test_custom_illustration_is_preserved(self):
        from PIL import Image
        from episode_images import ensure_episode_images
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'mythes').mkdir();(root/'assets').mkdir()
            cover=root/'assets/cover-mythes.jpg'
            Image.new('RGB',(16,16),'blue').save(cover)
            custom=root/'mythes/ep_1-illustration.jpg'
            Image.new('RGB',(16,16),'red').save(custom)
            original=custom.read_bytes()
            ep=dict(number=1,titre='Un soleil pressé',texte='Un conte.',audio='ep_1.mp3',image=custom.name,image_kind='illustration')
            (root/'mythes/ep_1.json').write_text(json.dumps(ep))
            ensure_episode_images(root)
            ensure_episode_images(root)
            self.assertEqual(custom.read_bytes(),original)
            result=json.loads((root/'mythes/ep_1.json').read_text())
            self.assertEqual(result['image'],custom.name)
            self.assertEqual(result['image_kind'],'illustration')

    def test_automatic_miniature_reuses_illustrated_show_cover(self):
        from PIL import Image
        from episode_images import ensure_episode_images
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'episodes').mkdir();(root/'assets').mkdir()
            cover=root/'assets/cover.jpg';Image.new('RGB',(16,16),'gold').save(cover)
            ep=dict(number=1,titre='Une quête',texte='Un conte.',audio='ep_1.mp3')
            (root/'episodes/ep_1.json').write_text(json.dumps(ep))
            ensure_episode_images(root)
            self.assertEqual((root/'episodes/ep_1.jpg').read_bytes(),cover.read_bytes())
