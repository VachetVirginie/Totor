"""Trois collections, pages d'épisode et flux séparés ; URL audio historiques stables."""
import html
import json
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ITUNES = 'http://www.itunes.com/dtds/podcast-1.0.dtd'
ET.register_namespace('itunes', ITUNES)
PODCAST = json.loads((ROOT / 'podcast.json').read_text(encoding='utf-8'))
MYTHS = json.loads((ROOT / 'mythes.json').read_text(encoding='utf-8'))
KAMA = json.loads((ROOT / 'kama.json').read_text(encoding='utf-8'))
SERIES = {
    'hector': {'data': 'episodes', 'page': 'hector-braise', 'audio': 'episodes',
               'feed': 'feed.xml', 'cover': 'assets/cover.jpg', 'meta': PODCAST,
               'intro': 'Les petites quêtes du château de Clairétoile.'},
    'mythes': {'data': 'mythes', 'page': 'mythes', 'audio': 'mythes/episodes',
               'feed': 'mythes/feed.xml', 'cover': 'assets/cover-mythes.jpg', 'meta': MYTHS,
               'intro': 'Les légendes du monde, racontées pour les petits curieux.'},
    'kama': {'data': 'kama', 'page': 'kama', 'audio': 'kama/episodes',
             'feed': 'kama/feed.xml', 'cover': 'assets/cover-kama.jpg', 'meta': KAMA,
             'intro': 'Les petites aventures d’un très grand héros de trois ans et demi.'},
}
esc = html.escape
from site_ui import layout, audio_html, reader_body, collection_body, home_body, build_spotify, cover_path


def history(root, collection='hector'):
    folder = Path(root) / SERIES[collection]['data']
    episodes = [json.loads(p.read_text(encoding='utf-8')) for p in folder.glob('ep_*.json')]
    for episode in episodes:
        if not isinstance(episode.get('number'), int) or episode['number'] < 1:
            raise ValueError('Numéro d’épisode invalide.')
        if not re.fullmatch(r'[a-zA-Z0-9_-]+\.(?:mp3|wav)', episode.get('audio', '')):
            raise ValueError('Nom de fichier audio invalide.')
    if len({ep['number'] for ep in episodes}) != len(episodes):
        raise ValueError('Numéros d’épisode dupliqués.')
    return sorted(episodes, key=lambda e: e['number'], reverse=True)


def validate_cover(path):
    if not path.exists():
        raise ValueError(f'Ajouter {path.name} avant la publication.')
    from PIL import Image
    with Image.open(path) as image:
        w, h = image.size
        if image.format != 'JPEG' or w != h or not 1400 <= w <= 3000 or image.mode != 'RGB':
            raise ValueError('Couverture requise : JPEG RGB carré de 1400 à 3000 pixels.')


def build_collection(root, output, url, email, key, require_cover):
    series = SERIES[key]
    episodes = history(root, key)
    meta = series['meta']
    if require_cover:
        validate_cover(root / series['cover'])
    page_folder = output / series['page']
    page_folder.mkdir(parents=True, exist_ok=True)
    audio_folder = output / series['audio']
    audio_folder.mkdir(parents=True, exist_ok=True)
    rss = ET.Element('rss', version='2.0')
    channel = ET.SubElement(rss, 'channel')
    for tag, value in {'title': meta['title'], 'link': f'{url}/{series["page"]}/',
                       'language': meta['language'], 'description': meta['description']}.items():
        ET.SubElement(channel, tag).text = value
    ET.SubElement(channel, f'{{{ITUNES}}}author').text = meta['author']
    ET.SubElement(channel, f'{{{ITUNES}}}explicit').text = 'false'
    if email:
        owner = ET.SubElement(channel, f'{{{ITUNES}}}owner')
        ET.SubElement(owner, f'{{{ITUNES}}}name').text = meta['author']
        ET.SubElement(owner, f'{{{ITUNES}}}email').text = email
    if (root / series['cover']).exists():
        ET.SubElement(channel, f'{{{ITUNES}}}image', href=f'{url}/{cover_path(root, series)}')
    category = ET.SubElement(channel, f'{{{ITUNES}}}category', text='Kids & Family')
    ET.SubElement(category, f'{{{ITUNES}}}category', text='Stories for Kids')
    for index, ep in enumerate(episodes):
        audio = root / series['data'] / ep['audio']
        audio_url = f'{url}/{series["audio"]}/{ep["audio"]}'
        page_url = f'{url}/{series["page"]}/episode-{ep["number"]}.html'
        item = ET.SubElement(channel, 'item')
        for tag, value in {'title': f"Épisode {ep['number']} : {ep['titre']}",
            'description': ep.get('description') or ep['texte'], 'pubDate': ep['pub_date'],
            'guid': audio_url, 'link': page_url}.items():
            ET.SubElement(item, tag).text = value
        ET.SubElement(item, 'enclosure', url=audio_url, length=str(audio.stat().st_size),
                      type='audio/mpeg' if audio.suffix == '.mp3' else 'audio/wav')
        for tag, value in {'duration': str(ep['duration']), 'explicit': 'false', 'episode': str(ep['number'])}.items():
            ET.SubElement(item, f'{{{ITUNES}}}{tag}').text = value
        shutil.copy2(audio, audio_folder / ep['audio'])
        if ep.get('image'):
            if not re.fullmatch(r'ep_[0-9]+(?:-[a-z0-9-]+)?\.jpg', ep['image']):
                raise ValueError('Nom d’image d’épisode invalide.')
            image = root / series['data'] / ep['image']
            shutil.copy2(image, audio_folder / image.name)
            ET.SubElement(item, f'{{{ITUNES}}}image', href=f'{url}/{series["audio"]}/{image.name}')

        transcript = root / series['data'] / f'ep_{ep["number"]}.txt'
        if transcript.exists():
            shutil.copy2(transcript, audio_folder / transcript.name)
        older = episodes[index + 1] if index + 1 < len(episodes) else None
        newer = episodes[index - 1] if index > 0 else None
        body = reader_body(ep, series, key, older, newer)
        (page_folder / f'episode-{ep["number"]}.html').write_text(layout(ep['titre'], body, '../'), encoding='utf-8')
    body = collection_body(root, series, key, episodes)
    (page_folder / 'index.html').write_text(layout(meta['title'], body, '../', key), encoding='utf-8')
    ET.indent(rss)
    ET.ElementTree(rss).write(output / series['feed'], encoding='utf-8', xml_declaration=True)
    return episodes


def build_site(root, output, url, email='', require_cover=False):
    root, output = Path(root), Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'assets').mkdir(exist_ok=True)
    for series in SERIES.values():
        path = root / series['cover']
        if path.exists():
            shutil.copy2(path, output / series['cover'])
    for filename in ('jingle.mp3', 'jingle-mythes.mp3', 'jingle-kama.mp3'):
        jingle = root / 'assets' / filename
        if jingle.exists():
            shutil.copy2(jingle, output / 'assets' / filename)
    for filename in ('site.css', 'site.js'):
        shutil.copy2(ROOT / 'web' / filename, output / 'assets' / filename)
    all_episodes = {}
    for key in SERIES:
        all_episodes[key] = build_collection(root, output, url, email, key, require_cover)
    (output / 'index.html').write_text(layout('La bibliothèque', home_body(root, SERIES, all_episodes), current='home'), encoding='utf-8')
    build_spotify(root, output, url, SERIES, all_episodes)
    (output / '.nojekyll').touch()
