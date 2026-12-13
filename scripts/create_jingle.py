"""Compose un motif instrumental original, localement, sans API musicale.
Trois motifs selon la collection : quêtes en sol, mythes en ré, Kama en do.
"""
import argparse
import array
import io
import math
from pathlib import Path
import subprocess
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]


def compose(rate=44100, duration=10, collection='hector'):
    events = [(0.20, 392), (0.95, 493.88), (1.70, 587.33), (2.55, 659.26),
              (3.40, 587.33), (4.40, 493.88), (5.50, 440), (6.80, 392)]
    if collection == 'mythes':
        events = [(0.15,293.665),(0.85,349.228),(1.60,440),(2.40,523.251),(3.30,440),(4.40,392),(5.50,349.228),(6.80,293.665)]
    if collection == 'kama':
        events = [(0.05, 523.251), (0.45, 659.255), (0.85, 783.991), (1.45, 659.255), (1.85, 523.251), (2.40, 587.330), (2.80, 659.255), (3.20, 783.991), (3.65, 1046.502)]
    signal = [0.0] * int(rate * duration)
    for onset, frequency in events:
        start = int(onset * rate)
        for offset in range(min(int(3 * rate), len(signal) - start)):
            time = offset / rate
            envelope = (1 - math.exp(-time / 0.04)) * math.exp(-time / 0.9)
            tone = sum(gain * math.sin(2 * math.pi * frequency * harmonic * time)
                       for harmonic, gain in ((1, 1), (2, 0.22), (3, 0.06)))
            signal[start + offset] += tone * envelope
    if collection == 'kama':
        for onset in (0.1, 1.4, 2.7):
            for frequency in (261.626, 329.628, 391.995):
                start = int(onset * rate)
                for offset in range(min(int(1.0 * rate), len(signal) - start)):
                    t = offset / rate
                    signal[start + offset] += 0.18 * math.sin(2 * math.pi * frequency * t) * math.exp(-t / 0.14)
    for index in range(len(signal)):
        time = index / rate
        pad = 0.035 * (math.sin(2 * math.pi * 196 * time) + math.sin(2 * math.pi * 293.665 * time))
        signal[index] += pad * math.sin(math.pi * time / duration) ** 2
    dry = signal.copy()
    for delay, gain in ((0.16, 0.12), (0.31, 0.06)):
        shift = int(delay * rate)
        for index in range(shift, len(signal)):
            signal[index] += dry[index - shift] * gain
    peak = max(abs(value) for value in signal)
    pcm = array.array('h')
    for index, value in enumerate(signal):
        fade = min(1.0, index / (rate * 0.08), (len(signal) - 1 - index) / (rate * 1.2))
        pcm.append(round(32767 * 0.48 * value / peak * fade))
    if sys.byteorder != 'little':
        pcm.byteswap()
    return pcm.tobytes()


def main():
    import imageio_ffmpeg
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collection', choices=('hector','mythes','kama'), default='hector')
    args = parser.parse_args()
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(44100)
        output.writeframes(compose(duration=5 if args.collection == 'kama' else 10, collection=args.collection))
    destination = ROOT / {'hector': 'assets/jingle.mp3', 'mythes': 'assets/jingle-mythes.mp3', 'kama': 'assets/jingle-kama.mp3'}[args.collection]
    destination.parent.mkdir(exist_ok=True)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-y', '-i', 'pipe:0', '-b:a', '128k', str(destination)], input=buffer.getvalue(), check=True)
    print(f'Jingle original créé : {destination} — sans API musicale.')


if __name__ == '__main__':
    main()
