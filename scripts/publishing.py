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
CSS = '''body{font:1.1rem/1.65 system-ui,sans-serif;background:#faf6ed;color:#26382d;max-width:52rem;margin:auto;padding:1.5rem}a{color:#245e42}a:focus-visible,summary:focus-visible,audio:focus-visible{outline:3px solid #7d370c;outline-offset:4px}article,.collection{border-top:1px solid #69786d;padding:1.5rem 0}audio{width:100%}summary{cursor:pointer}img{max-width:100%;height:auto}.skip{position:absolute;left:-10000px}.skip:focus{position:static}nav{display:flex;flex-wrap:wrap;gap:1rem;margin:1rem 0}.meta{font-size:.95rem}'''
esc = html.escape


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


def layout(title, body, prefix='', current=None):
    nav = f'<a href="{prefix}index.html">Accueil</a>'
    for key, series in SERIES.items():
        selected = ' aria-current="page"' if current == key else ''
        nav += f'<a href="{prefix}{series["page"]}/index.html"{selected}>{esc(series["meta"]["title"])}</a>'
    return f'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(title)}</title><style>{CSS}</style></head>
<body><a class="skip" href="#contenu">Aller au contenu</a><header><nav aria-label="Collections">{nav}</nav></header><main id="contenu" tabindex="-1">{body}</main><footer><p>Voix générées avec des outils d’intelligence artificielle. Transcription disponible pour chaque épisode.</p></footer></body></html>'''


def audio_html(episode, audio_url):
    return f'''<audio controls preload="metadata" src="{esc(audio_url)}" aria-label="Écouter : {esc(episode['titre'])}"><a href="{esc(audio_url)}">Télécharger l’audio</a></audio><p><a href="{esc(audio_url)}">Télécharger cet épisode</a></p>'''


def cover_html(root, series, prefix):
    return f'<img src="{prefix}{series["cover"]}" width="240" height="240" alt="">' if (root / series['cover']).exists() else ''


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
        ET.SubElement(channel, f'{{{ITUNES}}}image', href=f'{url}/{series["cover"]}')
    category = ET.SubElement(channel, f'{{{ITUNES}}}category', text='Kids & Family')
    ET.SubElement(category, f'{{{ITUNES}}}category', text='Stories for Kids')
    cards = []
    for ep in episodes:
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
        image_html = ''
        if ep.get('image'):
            if not re.fullmatch(r'ep_[0-9]+(?:-[a-z0-9-]+)?\.jpg', ep['image']):
                raise ValueError('Nom d’image d’épisode invalide.')
            image = root / series['data'] / ep['image']
            shutil.copy2(image, audio_folder / image.name)
            ET.SubElement(item, f'{{{ITUNES}}}image', href=f'{url}/{series["audio"]}/{image.name}')
            image_html = f'<img src="../{series["audio"]}/{image.name}" width="200" height="200" alt="">'

        transcript = root / series['data'] / f'ep_{ep["number"]}.txt'
        if transcript.exists():
            shutil.copy2(transcript, audio_folder / transcript.name)
        audio_relative = f'../{series["audio"]}/{ep["audio"]}'
        tradition = f'<p class="meta">Tradition {esc(ep["tradition"])}.</p>' if ep.get('tradition') else ''
        transcription = ''.join(f'<p>{esc(p)}</p>' for p in ep['texte'].split('\n') if p.strip())
        cards.append(f'''<article id="episode-{ep['number']}" lang="{esc(ep['language'])}"><h2><a href="episode-{ep['number']}.html">{esc(ep['titre'])}</a></h2><p>Épisode {ep['number']}</p>{image_html}<p class="episode-description">{esc(ep.get('description', ''))}</p>{tradition}{audio_html(ep, audio_relative)}<details><summary>Lire la transcription</summary>{transcription}</details></article>''')
        body = f'''<article lang="{esc(ep['language'])}"><h1>{esc(ep['titre'])}</h1>{image_html}<p>{esc(ep.get('description', ''))}</p>{tradition}{audio_html(ep, audio_relative)}<section aria-labelledby="transcription"><h2 id="transcription">Transcription</h2>{transcription}</section></article><p><a href="index.html">Tous les épisodes de cette collection</a></p>'''
        (page_folder / f'episode-{ep["number"]}.html').write_text(layout(ep['titre'], body, '../'), encoding='utf-8')
    body = f'''{cover_html(root, series, '../')}<h1>{esc(meta['title'])}</h1><p>{esc(meta['description'])}</p><p><a href="../{series['feed']}">S’abonner au flux RSS de cette collection</a></p>{''.join(cards) or '<p>Le premier épisode arrive bientôt.</p>'}'''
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
    summaries = []
    for key, series in SERIES.items():
        episodes = build_collection(root, output, url, email, key, require_cover)
        latest = '<p>Premier épisode à venir.</p>'
        if episodes:
            episode = episodes[0]
            thumbnail = f'<img src="{series["audio"]}/{episode["image"]}" width="200" height="200" alt="">' if episode.get('image') else ''
            latest = f'<article><p class="meta">Dernier épisode</p><h3><a href="{series["page"]}/episode-{episode["number"]}.html">{esc(episode["titre"])}</a></h3>{thumbnail}<p class="episode-description">{esc(episode.get("description", ""))}</p></article>'
        summaries.append(f'''<section class="collection"><h2><a href="{series['page']}/index.html">{esc(series['meta']['title'])}</a></h2>{cover_html(root, series, '')}<p>{esc(series['meta']['description'])}</p>{latest}<p><a href="{series['page']}/index.html">Écouter les histoires</a> · <a href="{series['feed']}">Flux RSS</a></p></section>''')
    (output / 'index.html').write_text(layout('Les histoires du soir', '<h1>Les histoires du soir</h1><p>Trois collections pour explorer, rire, rêver et grandir à son rythme.</p>' + ''.join(summaries)), encoding='utf-8')
    (output / '.nojekyll').touch()
