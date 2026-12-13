"""Génération des quêtes, des mythes et de Kama ; pages et flux indépendants."""
import argparse
import datetime as dt
from email.utils import format_datetime
import json
import math
import os
from pathlib import Path
import shutil
import struct
import tempfile
import uuid
import wave

from audio import prepare_voice, resolve_voice, split_text, voice_and_mix
from gemini_retry import gemini_call
from publishing import ROOT, PODCAST, MYTHS, SERIES, ITUNES, build_site, history
from myths import load_catalog, myth_story
from kama import generate_kama_story
from episode_images import create_card, ensure_episode_images

TITLE = PODCAST['title']
LANGUAGES = {'Français': 'fr-FR', 'Anglais': 'en-US', 'Espagnol': 'es-ES'}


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


def generate_episode(collection, language, batch_id):
    series = SERIES[collection]
    episodes = history(ROOT, collection)
    previous = next((ep for ep in episodes if ep.get('batch_id') == batch_id), None)
    if previous:
        print(f"{series['meta']['title']} : épisode de ce lancement déjà sauvegardé, aucun appel répété.", flush=True)
        return previous
    if collection == 'mythes':
        language = 'Français'
    number = max((ep['number'] for ep in episodes), default=0) + 1
    prepared = prepare_voice(language, collection=collection)
    prepared['narration'] = collection
    drafts = ROOT / '.drafts' / collection
    drafts.mkdir(parents=True, exist_ok=True)
    draft_path = drafts / f'ep_{number}.json'
    legacy = ROOT / '.drafts' / f'ep_{number}.json'
    if collection == 'hector' and not draft_path.exists() and legacy.exists():
        draft_path = legacy
    if draft_path.exists():
        data = json.loads(draft_path.read_text(encoding='utf-8'))
        if data.get('language') != LANGUAGES[language]:
            raise ValueError('Le brouillon existant utilise une autre langue.')
        print(f'Reprise du brouillon {collection}, épisode {number}.', flush=True)
    elif collection == 'mythes':
        print('Lecture du catalogue public des mythes…', flush=True)
        catalog, commit = load_catalog()
        data = myth_story(catalog, commit, episodes)
    elif collection == 'kama':
        print(f'Écriture de Kama, épisode {number}…', flush=True)
        data = generate_kama_story(number, episodes, language)
    else:
        print(f'Écriture de l’épisode {number} avec Gemini…', flush=True)
        data = generate_story(number, episodes, language)
    data.update(language=LANGUAGES[language], collection=collection, batch_id=batch_id)
    draft_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"{series['meta']['title']} : {data['titre']} — {len(data['texte'].split())} mots.", flush=True)
    audio_name = f'ep_{number}.mp3'
    target = ROOT / series['data']
    target.mkdir(exist_ok=True)
    jingle = ROOT / {'hector': 'assets/jingle.mp3', 'mythes': 'assets/jingle-mythes.mp3', 'kama': 'assets/jingle-kama.mp3'}[collection]
    with tempfile.TemporaryDirectory() as temp:
        audio = Path(temp) / audio_name
        duration = voice_and_mix(data['texte'], audio, language, prepared=prepared, cache_dir=drafts, jingle_path=jingle)
        if collection == 'kama' and duration > 150:
            raise ValueError('Kama dépasse deux minutes trente. Raccourcir le brouillon avant publication ; audio jamais tronqué.')
        data.update(tts_model=prepared['model'], voice=prepared['voice'], number=number, audio=audio_name,
                    duration=duration, pub_date=format_datetime(dt.datetime.now(dt.timezone.utc)), image=f'ep_{number}.jpg', image_title=data['titre'])
        image = Path(temp) / data['image']
        create_card(data['titre'], number, collection, image)
        shutil.copy2(audio, target / audio_name)
        shutil.copy2(image, target / data['image'])
    (target / f'ep_{number}.txt').write_text(data['texte'], encoding='utf-8')
    (target / f'ep_{number}.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    ensure_episode_images(ROOT)
    draft_path.unlink(missing_ok=True)
    print(f'{collection} : épisode {number} sauvegardé avec son titre, sa description et son image.', flush=True)
    return data


def generate_collections(selection, language, batch_id):
    collections = tuple(SERIES) if selection == 'all' else ('hector', 'mythes') if selection == 'both' else (selection,)
    return [generate_episode(collection, language, batch_id) for collection in collections]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collection', choices=('both', 'all', 'hector', 'mythes', 'kama'), default='both')
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--build-only', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT / 'site')
    parser.add_argument('--local', action='store_true')
    parser.add_argument('--voice-demo', action='store_true')
    args = parser.parse_args()
    if (ROOT / '.env').exists() and not args.demo:
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env', override=False)
    url = 'https://example.invalid/Totor' if args.demo or args.voice_demo or args.local else base_url()
    email = os.getenv('PODCAST_EMAIL', '').strip()
    if args.demo or args.voice_demo:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'episodes').mkdir()
            (root / 'assets').mkdir()
            text = "Toc, toc... Entre, petit voyageur. Je m'appelle Hector, le chevalier des petits courages. Bienvenue au château de Clairétoile. Mon ami Braise s'est endormi. Demain, une nouvelle quête nous attend. Bonne nuit."
            filename = 'demo-gemini.mp3' if args.voice_demo else 'demo.wav'
            if args.voice_demo:
                duration = voice_and_mix(text, root / 'episodes' / filename, 'Français')
            else:
                demo_audio(root / 'episodes' / filename)
                duration = 1
            ep = dict(number=1, titre='Démonstration', texte=text, audio=filename, duration=duration,
                      language='fr-FR', pub_date=format_datetime(dt.datetime.now(dt.timezone.utc)))
            (root / 'episodes/ep_1.json').write_text(json.dumps(ep), encoding='utf-8')
            build_site(root, args.output, url)
    else:
        language = os.getenv('LANGUE', 'Français')
        resolve_voice(language)
        if not email and not args.local:
            raise ValueError('PODCAST_EMAIL est requis pour la vérification des flux.')
        if not args.build_only and not os.getenv('GEMINI_API_KEY', '').strip():
            raise ValueError('Renseigner GEMINI_API_KEY dans .env avant la génération.')
        ensure_episode_images(ROOT)
        build_site(ROOT, args.output, url, email, require_cover=not args.local)
        if not args.build_only:
            batch_file = ROOT / '.drafts/current-batch.json'
            batch_file.parent.mkdir(exist_ok=True)
            run_id = os.getenv('GITHUB_RUN_ID', '')
            if run_id:
                batch_id = 'github-' + run_id
            elif args.collection in ('both', 'all') and batch_file.exists():
                batch_id = json.loads(batch_file.read_text())['id']
            else:
                batch_id = 'local-' + str(uuid.uuid4())
            if args.collection in ('both', 'all') and not run_id:
                batch_file.write_text(json.dumps({'id': batch_id}))
            generate_collections(args.collection, language, batch_id)
            if args.collection in ('both', 'all') and not run_id:
                batch_file.unlink(missing_ok=True)
            build_site(ROOT, args.output, url, email, require_cover=not args.local)
    print(f'Site créé dans {args.output}')


if __name__ == '__main__':
    main()
