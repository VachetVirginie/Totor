import array
import io
import os
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
import tempfile
import unittest
import wave
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audio import make_wav, resolve_voice, mix_audio, synthesize_wav, voice_and_mix


def pcm_part(seconds=2):
    data = array.array('h', [1000, -1000] * (24000 * seconds // 2)).tobytes()
    return SimpleNamespace(inline_data=SimpleNamespace(data=data, mime_type='audio/L16;codec=pcm;rate=24000'))


class SpeechTests(unittest.TestCase):
    def test_voice_is_charon_in_supported_languages(self):
        with patch.dict(os.environ, {'GEMINI_VOICE': ''}):
            self.assertEqual(resolve_voice('Français'), ('Charon', 'fr-FR'))
            self.assertEqual(resolve_voice('Anglais'), ('Charon', 'en-US'))
            with self.assertRaises(ValueError):
                resolve_voice('Autre')

    def test_unknown_voice_rejected(self):
        with patch.dict(os.environ, {'GEMINI_VOICE': 'ff_siwis'}):
            with self.assertRaises(ValueError):
                resolve_voice('Français')

    def test_pcm_response_is_playable_wav(self):
        wav, seconds = make_wav([pcm_part()])
        self.assertEqual(seconds, 2)
        with wave.open(io.BytesIO(wav), 'rb') as audio:
            self.assertEqual(audio.getframerate(), 24000)
            self.assertEqual(audio.getnchannels(), 1)
            self.assertEqual(audio.getsampwidth(), 2)

    def test_empty_or_broken_response_rejected(self):
        for parts in ([], [SimpleNamespace(inline_data=SimpleNamespace(data=b'x', mime_type='audio/L16'))],
                      [SimpleNamespace(inline_data=SimpleNamespace(data=b'xx', mime_type='audio/unknown'))]):
            with self.assertRaises(ValueError):
                make_wav(parts)

    def test_incomplete_speech_is_not_cached(self):
        try:
            from google import genai
        except ImportError:
            self.skipTest('Installer requirements.txt pour le contrat SDK.')
        response = SimpleNamespace(candidates=[SimpleNamespace(finish_reason='MAX_TOKENS', content=SimpleNamespace(parts=[pcm_part()]))])
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {'GEMINI_API_KEY': 'offline-test'}), patch.object(genai, 'Client') as client:
            client.return_value.__enter__.return_value.models.generate_content.return_value = response
            with self.assertRaises(ValueError):
                synthesize_wav('Un conte.', {'voice': 'Charon', 'language': 'fr-FR', 'model': 'offline'}, temp)
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_cached_speech_avoids_a_second_api_call(self):
        try:
            from google import genai
        except ImportError:
            self.skipTest('Installer requirements.txt pour le contrat SDK.')
        response = SimpleNamespace(candidates=[SimpleNamespace(finish_reason='STOP', content=SimpleNamespace(parts=[pcm_part()]))])
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {'GEMINI_API_KEY': 'offline-test'}), patch.object(genai, 'Client') as client:
            request = client.return_value.__enter__.return_value.models.generate_content
            request.return_value = response
            settings = {'voice': 'Charon', 'language': 'fr-FR', 'model': 'offline'}
            first = synthesize_wav('Un conte.', settings, temp)
            self.assertEqual(synthesize_wav('Un conte.', settings, temp), first)
            self.assertEqual(request.call_count, 1)

    def test_mix_preserves_narration_duration(self):
        try:
            from pydub import AudioSegment
        except ImportError:
            self.skipTest('Installer requirements-audio.txt pour le mixage.')
        narration = AudioSegment.silent(duration=12000)
        self.assertEqual(len(mix_audio(narration)), 15000)
        self.assertEqual(len(mix_audio(narration, AudioSegment.silent(duration=8000))), 28000)
        with self.assertRaises(ValueError):
            mix_audio(narration, AudioSegment.silent(duration=1000))

    def test_outro_starts_after_intact_last_words_and_pause(self):
        from pydub import AudioSegment
        from pydub.generators import Sine
        narration = Sine(440).to_audio_segment(duration=4000)
        jingle = Sine(880).to_audio_segment(duration=8000)
        result = mix_audio(narration, jingle)
        # Les dernières paroles doivent rester identiques, sans fondu ni musique.
        self.assertEqual(result[6000:10000].raw_data, narration.raw_data)
        self.assertEqual(result[10000:12000].rms, 0)
        self.assertGreater(result[12000:13000].rms, 0)

    def test_mp3_with_jingle_is_decodable(self):
        try:
            import imageio_ffmpeg
        except ImportError:
            self.skipTest('Installer requirements-audio.txt pour le MP3.')
        encoder = imageio_ffmpeg.get_ffmpeg_exe()
        wav, _ = make_wav([pcm_part()])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'jingle.wav'
            source.write_bytes(wav)
            music = root / 'jingle.mp3'
            subprocess.run([encoder, '-v', 'error', '-i', str(source), str(music)], check=True)
            with patch('audio.synthesize_wav', return_value=wav):
                output = root / 'episode.mp3'
                duration = voice_and_mix('Bonsoir.', output, 'Français', prepared={'encoder': encoder}, jingle_path=music)
            decoded = subprocess.run([encoder, '-v', 'error', '-i', str(output), '-f', 'wav', 'pipe:1'], check=True, capture_output=True)
            with wave.open(io.BytesIO(decoded.stdout), 'rb') as audio:
                self.assertGreater(len(audio.readframes(24000)), 24000)
            self.assertEqual(duration, 8)
