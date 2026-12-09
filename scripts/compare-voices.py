"""Extrait Gemini Flash TTS et comparaison avec l'extrait Kokoro existant.
Documentation : https://ai.google.dev/gemini-api/docs/speech-generation
"""
import html
import io
import os
from pathlib import Path
import subprocess
import wave

from audio import prepare_voice, synthesize_wav

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'gemini-2.5-flash-preview-tts'
VOICE = 'Charon'


def sample_text():
    archived = ROOT / 'site/episodes/demo-gemini-charon.txt'
    if archived.exists():
        return archived.read_text(encoding='utf-8')
    raise ValueError('La comparaison historique nécessite son texte archivé. Utiliser generate.py --voice-demo pour un nouvel extrait du chevalier.')



def main():
    from dotenv import load_dotenv
    import imageio_ffmpeg
    load_dotenv(ROOT / '.env', override=False)
    key = os.getenv('GEMINI_API_KEY', '').strip()
    if not key:
        raise ValueError('La clé GEMINI_API_KEY est vide dans .env.')
    text = sample_text()
    settings = prepare_voice('Français')
    wav_bytes = synthesize_wav(text, settings)
    with wave.open(io.BytesIO(wav_bytes), 'rb') as audio:
        duration = audio.getnframes() / audio.getframerate()
    folder = ROOT / 'site/episodes'
    folder.mkdir(parents=True, exist_ok=True)
    stem = f'demo-gemini-{VOICE.lower()}'
    wav_path = folder / f'{stem}.wav'
    mp3_path = folder / f'{stem}.mp3'
    wav_path.write_bytes(wav_bytes)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-y', '-i', str(wav_path), '-b:a', '128k', str(mp3_path)], check=True)
    (folder / f'{stem}.txt').write_text(text, encoding='utf-8')
    page = f'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Comparer les voix d’Hector</title>
<style>body{{font:1.1rem/1.6 system-ui;max-width:48rem;margin:auto;padding:1.5rem;background:#faf6ed;color:#26382d}}audio{{width:100%}}section{{margin:2rem 0}}a{{color:#245e42}}:focus-visible{{outline:3px solid #7d370c;outline-offset:4px}}</style></head>
<body><main><h1>Comparer les voix d’Hector</h1><p>Le même texte, deux moteurs de synthèse. Aucun jingle sur cet essai Gemini.</p>
<section><h2>Gemini — voix Charon</h2><p>Durée : {duration:.0f} secondes.</p><audio controls preload="none" aria-label="Écouter Gemini, voix Charon" src="episodes/{stem}.mp3"></audio><p><a href="episodes/{stem}.mp3">Télécharger l’extrait Gemini</a></p></section>
<section><h2>Kokoro — voix française Siwis</h2><audio controls preload="none" aria-label="Écouter Kokoro, voix Siwis" src="episodes/demo-kokoro.mp3"></audio><p><a href="episodes/demo-kokoro.mp3">Télécharger l’extrait Kokoro</a></p></section>
<section><h2>Transcription commune</h2><p>{html.escape(text)}</p></section><p><a href="index.html">Retour au podcast</a></p></main></body></html>'''
    (ROOT / 'site/comparaison.html').write_text(page, encoding='utf-8')
    print(f'Extrait créé : {mp3_path} ({duration:.1f} secondes).')
    print('Comparaison : http://127.0.0.1:8000/comparaison.html')


if __name__ == '__main__':
    main()
