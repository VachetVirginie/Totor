"""Création des petites aventures de Kama, avec une bible et une longueur propres."""
import json
import os
from pathlib import Path
from gemini_retry import gemini_call

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ('titre', 'description', 'objet', 'problematique', 'texte')

def generate_kama_story(number, episodes, language):
    from google import genai
    from google.genai import types
    key = os.getenv('GEMINI_API_KEY', '').strip()
    if not key:
        raise ValueError('GEMINI_API_KEY manquante.')
    brief = (ROOT / 'docs/kama/univers.md').read_text(encoding='utf-8')
    previous = [{'titre': e['titre'], 'objet': e.get('objet'), 'problematique': e.get('problematique')} for e in episodes]
    prompt = f"""Écris en {language} l’épisode {number} de Kama — Les petites grandes aventures.
Bible obligatoire : {brief}
Épisodes déjà publiés, à ne pas répéter : {json.dumps(previous, ensure_ascii=False)}.
Invente une situation inédite, une seule aventure, à hauteur d’enfant. Le texte contient 210 à 240 mots.
Retourne un titre court sans numéro, une description accrocheuse de deux phrases sans dévoiler la chute,
l’objet du jeu, la problématique quotidienne et le texte intégral à lire. Aucun lien ni didascalie.
Le nom s’écrit Kama avec un K, Mia est une chienne shiba et Hijo un chat noir."""
    schema = {'type': 'OBJECT', 'properties': {key: {'type': 'STRING'} for key in FIELDS}, 'required': list(FIELDS)}
    with genai.Client(api_key=key, http_options=types.HttpOptions(timeout=180000, retry_options=types.HttpRetryOptions(attempts=1))) as client:
        for _ in range(3):
            response = gemini_call(lambda: client.models.generate_content(
                model=os.getenv('GEMINI_MODEL', '').strip() or 'gemini-3.5-flash-lite', contents=prompt,
                config=types.GenerateContentConfig(response_mime_type='application/json', response_schema=schema)), 'Écriture de Kama')
            data = json.loads(response.text or '{}')
            if not all(isinstance(data.get(key), str) and data[key].strip() for key in FIELDS):
                raise ValueError('Réponse Kama incomplète.')
            words = len(data['texte'].split())
            if 210 <= words <= 240 and data['titre'].casefold() not in {e['titre'].casefold() for e in episodes}:
                return data
            prompt += f'\nRéessaie : {words} mots dans la dernière version. Respecte 210 à 240 mots et un titre inédit.'
    raise ValueError('Histoire de Kama hors longueur ou titre déjà utilisé après trois essais.')
