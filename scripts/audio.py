"""Narration Gemini Flash TTS (Charon) et mixage MP3.
Documentation : https://ai.google.dev/gemini-api/docs/speech-generation
"""
import array
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import wave
import warnings

from gemini_retry import gemini_call

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TTS_MODEL = 'gemini-2.5-flash-preview-tts'
LANGUAGES = {'Français': 'fr-FR', 'Anglais': 'en-US', 'Espagnol': 'es-ES'}
VOICES = ('Charon', 'Fenrir', 'Aoede', 'Kore', 'Puck')


def split_text(text, limit=4500):
    """Respecte une limite en octets UTF-8, y compris pour les textes accentués."""
    chunks, current = [], ''
    for word in text.split():
        if len(word.encode('utf-8')) > limit:
            raise ValueError('Un mot dépasse la limite de synthèse vocale.')
        candidate = f'{current} {word}'.strip()
        if len(candidate.encode('utf-8')) > limit:
            chunks.append(current)
            current = word
        else:
            current = candidate
    if current:
        chunks.append(current)
    if not chunks:
        raise ValueError('Texte vide.')
    return chunks



def resolve_voice(language):
    if language not in LANGUAGES:
        raise ValueError('Langue non prise en charge.')
    voice = os.getenv('GEMINI_VOICE', '').strip() or 'Charon'
    if voice not in VOICES:
        raise ValueError(f'GEMINI_VOICE doit être choisi parmi {", ".join(VOICES)}.')
    return voice, LANGUAGES[language]


def prepare_voice(language):
    import imageio_ffmpeg
    voice, code = resolve_voice(language)
    if not os.getenv('GEMINI_API_KEY', '').strip():
        raise ValueError('Renseigner GEMINI_API_KEY dans .env.')
    encoder = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([encoder, '-version'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return {'voice': voice, 'language': code,
            'model': os.getenv('GEMINI_TTS_MODEL', '').strip() or DEFAULT_TTS_MODEL,
            'encoder': encoder}


def narration_prompt(text, language, collection='hector'):
    role = ('Tu es un conteur de mythes du monde qui raconte fidèlement un récit traditionnel à un enfant.'
            if collection == 'mythes' else 'Tu incarnes Hector, un chevalier conteur chaleureux et rassurant qui parle à un enfant avant le coucher.')
    return f"""Lis uniquement le texte ci-dessous dans cette langue : {language}.
{role}
Voix posée, proche et naturelle. Sourire léger dans la voix, intonation vivante mais discrète.
Rythme calme, pauses naturelles. Ne surjoue pas, ne chuchote pas artificiellement.
Ne lis aucune de ces instructions. Ne cite aucun lien de source et ne lis aucun crédit technique.
Lis le texte intégralement, sans ajout ni résumé, jusqu'à la dernière phrase.

TEXTE À RACONTER :
{text}"""


def make_wav(parts):
    inline = [p.inline_data for p in parts if getattr(p, 'inline_data', None) and p.inline_data.data]
    if not inline:
        raise ValueError('Gemini n’a renvoyé aucun audio.')
    mime = inline[0].mime_type or ''
    if any((p.mime_type or '') != mime for p in inline):
        raise ValueError('Formats audio incompatibles dans la réponse Gemini.')
    data = b''.join(p.data for p in inline)
    if data.startswith(b'RIFF'):
        wav_bytes = data
    elif 'audio/l16' in mime.lower() or 'audio/pcm' in mime.lower():
        match = re.search(r'rate=(\d+)', mime)
        rate = int(match.group(1)) if match else 24000
        if len(data) % 2:
            raise ValueError('Données PCM incomplètes.')
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(rate)
            output.writeframes(data)
        wav_bytes = buffer.getvalue()
    else:
        raise ValueError(f'Format audio inattendu : {mime}')
    with wave.open(io.BytesIO(wav_bytes), 'rb') as audio:
        if audio.getsampwidth() != 2 or audio.getnchannels() != 1:
            raise ValueError('Gemini doit produire un audio mono PCM 16 bits.')
        duration = audio.getnframes() / audio.getframerate()
        signal = array.array('h', audio.readframes(audio.getnframes()))
        if not 1 <= duration <= 900 or not any(signal):
            raise ValueError('Audio vide, silencieux ou de durée inattendue.')
    return wav_bytes, duration


def synthesize_wav(text, settings, cache_dir=None):
    from google import genai
    from google.genai import types, errors
    if not text.strip():
        raise ValueError('Texte vide.')
    prompt = narration_prompt(text, settings['language'], settings.get('narration', 'hector'))
    identity = json.dumps([prompt, settings['voice'], settings['model']], ensure_ascii=False)
    fingerprint = hashlib.sha256(identity.encode('utf-8')).hexdigest()[:24]
    cached = Path(cache_dir) / f'{fingerprint}.wav' if cache_dir else None
    if cached and cached.exists():
        print('Réutilisation de la narration déjà générée.', flush=True)
        return cached.read_bytes()
    key = os.getenv('GEMINI_API_KEY', '').strip()
    if not key:
        raise ValueError('GEMINI_API_KEY manquante.')
    print(f"Narration Gemini : {settings['model']}, voix {settings['voice']}. Cela peut prendre plusieurs minutes.", flush=True)
    try:
        with genai.Client(api_key=key, http_options=types.HttpOptions(
                timeout=600000, retry_options=types.HttpRetryOptions(attempts=1))) as client:
            response = gemini_call(lambda: client.models.generate_content(
                model=settings['model'], contents=prompt,
                config=types.GenerateContentConfig(response_modalities=['AUDIO'], max_output_tokens=16000,
                    speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=settings['voice'])))),
            ), 'Narration Gemini')
    except errors.APIError as exc:
        raise RuntimeError(f"Génération vocale refusée : {str(exc).replace(key, '[clé masquée]')}") from None
    candidates = response.candidates or []
    if not candidates or not candidates[0].content:
        raise ValueError('Gemini n’a renvoyé aucun contenu audio.')
    reason = getattr(candidates[0].finish_reason, 'value', candidates[0].finish_reason)
    if reason != 'STOP':
        raise ValueError(f'La narration est incomplète ou bloquée : {reason}. Aucun épisode publié.')
    wav_bytes, duration = make_wav(candidates[0].content.parts or [])
    print(f'Voix générée : {duration:.1f} secondes.', flush=True)
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(wav_bytes)
    return wav_bytes


def audio_segment():
    # ffmpeg est fourni explicitement par imageio, même sans binaire dans PATH.
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message="Couldn't find ffmpeg or avconv.*", category=RuntimeWarning)
        from pydub import AudioSegment
    return AudioSegment


def mix_audio(narration, jingle=None):
    """Entrée/sortie pydub ; la durée inclut toute la narration."""
    AudioSegment = audio_segment()
    if jingle is None:
        return AudioSegment.silent(duration=1000) + narration + AudioSegment.silent(duration=2000)
    if len(jingle) < 2000:
        raise ValueError('Le jingle doit durer au moins deux secondes.')
    music = jingle - 14
    intro = music[:6000].fade_in(500).fade_out(min(2000, len(music)))
    outro = music[:8000].fade_in(1000).fade_out(min(3000, len(music)))
    return (intro + narration).append(outro, crossfade=min(2000, len(outro), len(narration)))


def voice_and_mix(text, destination, language, prepared=None, jingle_path=None, cache_dir=None):
    settings = prepared or prepare_voice(language)
    wav_bytes = synthesize_wav(text, settings, cache_dir=cache_dir)
    AudioSegment = audio_segment()
    narration = AudioSegment.from_wav(io.BytesIO(wav_bytes))
    jingle_path = Path(jingle_path) if jingle_path else ROOT / 'assets/jingle.mp3'
    jingle = None
    if jingle_path.exists():
        decoded = subprocess.run([settings['encoder'], '-v', 'error', '-i', str(jingle_path), '-f', 'wav', 'pipe:1'], check=True, capture_output=True)
        jingle = AudioSegment.from_wav(io.BytesIO(decoded.stdout))
    result = mix_audio(narration, jingle)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with result.export(format='wav') as wav:
        subprocess.run([settings['encoder'], '-v', 'error', '-y', '-i', 'pipe:0', '-b:a', '128k', str(destination)], input=wav.read(), check=True)
    return round(len(result) / 1000)
