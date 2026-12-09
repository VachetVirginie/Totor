"""Catalogue public petits-mythes : lecture seule, textes conservés sans liens oraux."""
import json
from pathlib import Path
import re
import urllib.error
import urllib.request

CATALOG_REPO = 'VachetVirginie/petits-mythes'
MAX_BYTES = 2_000_000


def fetch_json(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'Totor-Petits-Mythes/1.0', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read(MAX_BYTES + 1)
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError('Le catalogue des Petits Mythes est indisponible. Réessayer plus tard.') from None
    if len(raw) > MAX_BYTES:
        raise ValueError('Le catalogue dépasse la taille autorisée.')
    return json.loads(raw.decode('utf-8'))


def validate_catalog(data):
    if not isinstance(data, list) or not data:
        raise ValueError('Le catalogue des mythes est vide ou invalide.')
    seen = set()
    result = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError('Entrée de catalogue invalide.')
        identifier = item.get('id', '')
        if not isinstance(identifier, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', identifier) or identifier in seen:
            raise ValueError('Identifiant de mythe invalide ou dupliqué.')
        if not all(isinstance(item.get(key), str) and item[key].strip() for key in ('title', 'tradition')):
            raise ValueError('Titre ou tradition manquant dans le catalogue.')
        paragraphs = item.get('paragraphs')
        if not isinstance(paragraphs, list) or len(paragraphs) < 3 or not all(isinstance(p, str) and p.strip() for p in paragraphs):
            raise ValueError('Texte du mythe invalide.')
        text = '\n\n'.join(paragraphs)
        if not 100 <= len(text.split()) <= 2000 or re.search(r'https?://|www\.', text, re.I):
            raise ValueError('Texte trop court, trop long ou contenant un lien non souhaité.')
        # Conserver uniquement les données utiles ; les liens sources ne sont pas publiés.
        result.append({'id': identifier, 'title': item['title'].strip(),
                       'tradition': item['tradition'].strip(), 'paragraphs': paragraphs})
        seen.add(identifier)
    return result


def load_catalog():
    commit = fetch_json(f'https://api.github.com/repos/{CATALOG_REPO}/commits/main').get('sha', '')
    if not isinstance(commit, str) or not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Révision du catalogue invalide.')
    data = fetch_json(f'https://raw.githubusercontent.com/{CATALOG_REPO}/{commit}/histoires.json')
    return validate_catalog(data), commit


def select_myth(catalog, episodes):
    last = {}
    for episode in episodes:
        identifier = episode.get('catalog_id')
        if identifier:
            last[identifier] = max(last.get(identifier, 0), episode['number'])
    for item in catalog:
        if item['id'] not in last:
            return item
    return min(catalog, key=lambda item: last[item['id']])


def myth_story(catalog, commit, episodes):
    item = select_myth(catalog, episodes)
    return {'titre': item['title'], 'description': item['paragraphs'][0],
            'texte': '\n\n'.join(item['paragraphs']), 'language': 'fr-FR',
            'tradition': item['tradition'], 'catalog_id': item['id'],
            'catalog_commit': commit, 'catalog_repo': CATALOG_REPO}
