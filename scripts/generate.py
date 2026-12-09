"""Génération d'un épisode. --demo fonctionne sans réseau ni dépendance tierce."""
import argparse
import datetime as dt
import html
import json
import math
import os
from pathlib import Path
import shutil

from gemini_retry import gemini_call
from audio import prepare_voice, resolve_voice, split_text, voice_and_mix
import struct
import tempfile
import wave
import xml.etree.ElementTree as ET
from email.utils import format_datetime

ROOT = Path(__file__).resolve().parents[1]
PODCAST = json.loads((ROOT / 'podcast.json').read_text(encoding='utf-8'))
TITLE = PODCAST['title']
ITUNES = "http://www.itunes.com/dtds/podcast-1.0.dtd"
ET.register_namespace('itunes', ITUNES)
LANGUAGES = {'Français': 'fr-FR', 'Anglais': 'en-US', 'Espagnol': 'es-ES'}



def history(root):
    files = sorted((root / 'episodes').glob('ep_*.json'))
    episodes = [json.loads(p.read_text(encoding='utf-8')) for p in files]
    return sorted(episodes, key=lambda e: e['number'], reverse=True)


def base_url():
    value = os.getenv('BASE_URL', '').rstrip('/')
    if not value:
        repository = os.getenv('GITHUB_REPOSITORY', '')
        if '/' not in repository:
            raise ValueError('Configurer BASE_URL ou GITHUB_REPOSITORY.')
        owner, repo = repository.split('/', 1)
        value = f'https://{owner.lower()}.github.io/{repo}'
    if not value.startswith('https://'):
        raise ValueError('BASE_URL doit commencer par https://.')
    return value


def generate_story(number, episodes, language):
    from google import genai
    from google.genai import types
    key = os.getenv('GEMINI_API_KEY', '').strip()
    if not key:
        raise ValueError('GEMINI_API_KEY manquante.')
    schema = {'type': 'OBJECT', 'properties': {
        k: {'type': 'STRING'} for k in ('titre', 'description', 'compagnon', 'objet', 'problematique', 'texte')
    }, 'required': ['titre', 'description', 'compagnon', 'objet', 'problematique', 'texte']}
    brief = (ROOT / 'docs/univers.md').read_text(encoding='utf-8')
    dragon = 'Braise accompagne cette quête.' if number % 3 == 1 else 'Hector mène cette quête sans Braise.'
    prompt = f"""Écris en {language} l'épisode {number} du podcast « {TITLE} ».
    Respecte cette bible éditoriale :
    {brief}
    Pour cet épisode : {dragon}
    Épisodes précédents : {json.dumps([{'titre': e['titre'], 'objet': e.get('objet'), 'problematique': e.get('problematique')} for e in episodes], ensure_ascii=False)}.
    Propose une quête inédite avec un objet concret et une difficulté quotidienne d'enfant.
    Le texte lu doit contenir 380 à 420 mots. Aucune didascalie ni titre dans le texte.
    Retourne le titre court sans numéro, une description accrocheuse de deux phrases sans dévoiler la fin, compagnon (Braise ou aucun), objet, problematique et texte.
    Hector est un chevalier humain, et son foyer un donjon de château."""
    with genai.Client(api_key=key, http_options=types.HttpOptions(timeout=180000, retry_options=types.HttpRetryOptions(attempts=1))) as client:
        for attempt in range(3):
            response = gemini_call(lambda: client.models.generate_content(
                model=os.getenv('GEMINI_MODEL', '').strip() or 'gemini-3.5-flash-lite', contents=prompt,
                config=types.GenerateContentConfig(response_mime_type='application/json', response_schema=schema),
            ), 'Écriture du conte')
            data = json.loads(response.text or '{}')
            if not all(isinstance(data.get(k), str) and data[k].strip() for k in schema['required']):
                raise ValueError('Réponse Gemini incomplète.')
            words = len(data['texte'].split())
            if 380 <= words <= 420 and data['titre'].casefold() not in {e['titre'].casefold() for e in episodes}:
                return data
            prompt += f'\nRéessaie : la dernière réponse contenait {words} mots. Respecte la longueur et un titre inédit.'
    raise ValueError('Texte hors longueur ou titre déjà utilisé après trois essais.')



def demo_audio(path):
    """Bip de validation uniquement : ce fichier n'est pas un épisode narré."""
    with wave.open(str(path), 'wb') as output:
        output.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        output.writeframes(b''.join(struct.pack('<h', int(1800 * math.sin(2 * math.pi * 440 * i / 16000))) for i in range(16000)))


def build_site(root, output, url, email='', require_cover=False):
    episodes = history(root)
    output.mkdir(parents=True, exist_ok=True)
    cover = root / 'assets/cover.jpg'
    if require_cover:
        if not cover.exists():
            raise ValueError('Ajouter assets/cover.jpg avant la publication.')
        from PIL import Image
        with Image.open(cover) as image:
            w, h = image.size
            if image.format != 'JPEG' or w != h or not 1400 <= w <= 3000 or image.mode != 'RGB':
                raise ValueError('Couverture requise : JPEG RGB carré de 1400 à 3000 pixels.')
    rss = ET.Element('rss', version='2.0')
    channel = ET.SubElement(rss, 'channel')
    for tag, value in {'title': TITLE, 'link': url, 'language': 'fr', 'description': PODCAST['description']}.items():
        ET.SubElement(channel, tag).text = value
    ET.SubElement(channel, f'{{{ITUNES}}}author').text = PODCAST['author']
    ET.SubElement(channel, f'{{{ITUNES}}}explicit').text = 'false'
    if email:
        owner = ET.SubElement(channel, f'{{{ITUNES}}}owner')
        ET.SubElement(owner, f'{{{ITUNES}}}name').text = PODCAST['author']
        ET.SubElement(owner, f'{{{ITUNES}}}email').text = email
    if cover.exists():
        ET.SubElement(channel, f'{{{ITUNES}}}image', href=f'{url}/assets/cover.jpg')
    category = ET.SubElement(channel, f'{{{ITUNES}}}category', text='Kids & Family')
    ET.SubElement(category, f'{{{ITUNES}}}category', text='Stories for Kids')
    cards = []
    esc = html.escape
    for ep in episodes:
        audio = root / 'episodes' / ep['audio']
        item = ET.SubElement(channel, 'item')
        for tag, value in {'title': f"Épisode {ep['number']} : {ep['titre']}", 'description': ep.get('description') or ep['texte'], 'pubDate': ep['pub_date'], 'guid': f"{url}/episodes/{ep['audio']}", 'link': f"{url}/#episode-{ep['number']}"}.items():
            ET.SubElement(item, tag).text = value
        ET.SubElement(item, 'enclosure', url=f"{url}/episodes/{ep['audio']}", length=str(audio.stat().st_size), type='audio/mpeg' if audio.suffix == '.mp3' else 'audio/wav')
        ET.SubElement(item, f'{{{ITUNES}}}duration').text = str(ep['duration'])
        ET.SubElement(item, f'{{{ITUNES}}}explicit').text = 'false'
        ET.SubElement(item, f'{{{ITUNES}}}episode').text = str(ep['number'])
        text = ''.join(f'<p>{esc(p)}</p>' for p in ep['texte'].split('\n') if p.strip())
        cards.append(f'''<article id="episode-{ep['number']}" lang="{esc(ep['language'])}"><h2>{esc(ep['titre'])}</h2>
        <p>Épisode {ep['number']}</p><audio controls preload="metadata" src="episodes/{esc(ep['audio'])}" aria-label="Écouter : {esc(ep['titre'])}"><a href="episodes/{esc(ep['audio'])}">Télécharger l’audio</a></audio>
        <p><a href="episodes/{esc(ep['audio'])}">Télécharger cet épisode</a></p><details><summary>Lire la transcription</summary>{text}</details></article>''')
    ET.indent(rss)
    ET.ElementTree(rss).write(output / 'feed.xml', encoding='utf-8', xml_declaration=True)
    artwork = '<img src="assets/cover.jpg" width="240" height="240" alt="">' if cover.exists() else ''
    page = f'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(TITLE)}</title>
    <link rel="alternate" type="application/rss+xml" title="Flux du podcast" href="feed.xml">
    <style>body{{font:1.1rem/1.6 system-ui,sans-serif;background:#faf6ed;color:#26382d;max-width:48rem;margin:auto;padding:1.5rem}}a{{color:#245e42}}a:focus-visible,summary:focus-visible,audio:focus-visible{{outline:3px solid #7d370c;outline-offset:4px}}article{{border-top:1px solid #69786d;padding:1.5rem 0}}audio{{width:100%}}summary{{cursor:pointer}}img{{max-width:100%;height:auto}}</style></head>
    <body><header>{artwork}<h1>{esc(TITLE)}</h1><p>Les quêtes du soir d’Hector, au château de Clairétoile.</p><a href="feed.xml">S’abonner au flux RSS</a></header>
    <main aria-label="Épisodes">{''.join(cards) or '<p>Le premier conte arrive bientôt.</p>'}</main><footer><p>Histoires et voix générées avec des outils d’intelligence artificielle.</p></footer></body></html>'''
    (output / 'index.html').write_text(page, encoding='utf-8')
    (output / '.nojekyll').touch()
    for folder in ('episodes', 'assets'):
        target = output / folder
        target.mkdir(exist_ok=True)
        for source in (root / folder).iterdir():
            if source.suffix in ('.mp3', '.wav', '.txt', '.jpg'):
                shutil.copy2(source, target / source.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--build-only', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT / 'site')
    parser.add_argument('--local', action='store_true', help='Génération locale sans couverture ni adresse publique.')
    parser.add_argument('--voice-demo', action='store_true', help='Extrait parlé Gemini avec la clé de .env.')
    args = parser.parse_args()
    env_path = ROOT / '.env'
    if env_path.exists() and not args.demo:
        from dotenv import load_dotenv
        load_dotenv(env_path, override=False)
    url = 'https://example.invalid/atelier-objets-trouves' if args.demo or args.voice_demo or args.local else base_url()
    email = os.getenv('PODCAST_EMAIL', '').strip()
    if args.demo or args.voice_demo:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'episodes').mkdir()
            (root / 'assets').mkdir()
            text = "Toc, toc... Entre, petit voyageur. Je m'appelle Hector, le chevalier des petits courages. Bienvenue au château de Clairétoile. Ma maison se trouve dans le donjon, la grande tour au milieu du château. Près du coffre, mon ami Braise s'est endormi. C'est un dragon aux écailles cuivrées. Demain, nous partirons retrouver un objet égaré. Peut-être aiderons-nous un enfant à demander de l'aide. Pour ce soir, la lanterne se repose. Tu peux fermer les yeux. Bonne nuit."
            if args.voice_demo:
                filename = 'demo-gemini.mp3'
                duration = voice_and_mix(text, root / 'episodes' / filename, 'Français')
                title = 'Écouter Hector — voix Gemini Charon'
            else:
                filename = 'demo.wav'
                demo_audio(root / 'episodes' / filename)
                duration = 1
                title = 'Démonstration technique — bip sonore'
                text = 'Ceci est une démonstration technique sans voix générée.'
            ep = dict(number=1, titre=title, texte=text, audio=filename, duration=duration, language='fr-FR', pub_date=format_datetime(dt.datetime.now(dt.timezone.utc)))
            (root / 'episodes/ep_1.json').write_text(json.dumps(ep), encoding='utf-8')
            build_site(root, args.output, url)
    else:
        language = os.getenv('LANGUE', 'Français')
        resolve_voice(language)
        if not email and not args.local:
            raise ValueError('PODCAST_EMAIL est requis pour la vérification du flux par les plateformes.')
        if not args.build_only and not os.getenv('GEMINI_API_KEY', '').strip():
            raise ValueError('Renseigner GEMINI_API_KEY dans .env avant la génération.')
        # Vérifier les prérequis avant de consommer les API.
        build_site(ROOT, args.output, url, email, require_cover=not args.local)
        if not args.build_only:
            episodes = history(ROOT)
            number = max((e['number'] for e in episodes), default=0) + 1
            prepared = prepare_voice(language)
            drafts = ROOT / '.drafts'
            drafts.mkdir(exist_ok=True)
            draft_path = drafts / f'ep_{number}.json'
            if draft_path.exists():
                data = json.loads(draft_path.read_text(encoding='utf-8'))
                if data.get('language') != LANGUAGES[language]:
                    raise ValueError('Le brouillon existant utilise une autre langue.')
                print(f'Reprise du brouillon de l’épisode {number}.', flush=True)
            else:
                print(f'Écriture de l’épisode {number} avec Gemini…', flush=True)
                data = generate_story(number, episodes, language)
                data['language'] = LANGUAGES[language]
                draft_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f"Texte prêt : {data['titre']} — {len(data['texte'].split())} mots.", flush=True)
            audio_name = f'ep_{number}.mp3'
            with tempfile.TemporaryDirectory() as temp:
                audio = Path(temp) / audio_name
                duration = voice_and_mix(data['texte'], audio, language, prepared=prepared, cache_dir=drafts)
                data.update(tts_model=prepared['model'], voice=prepared['voice'], number=number, audio=audio_name, duration=duration, language=LANGUAGES[language], pub_date=format_datetime(dt.datetime.now(dt.timezone.utc)))
                shutil.copy2(audio, ROOT / 'episodes' / audio_name)
            (ROOT / f'episodes/ep_{number}.txt').write_text(data['texte'], encoding='utf-8')
            (ROOT / f'episodes/ep_{number}.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
            build_site(ROOT, args.output, url, email, require_cover=not args.local)
            draft_path.unlink(missing_ok=True)
            print(f'Épisode {number} généré. Écouter et relire avant publication.')
    print(f'Site créé dans {args.output}')


if __name__ == '__main__':
    main()
