"""Charge la voix Piper une fois et écrit un WAV par message reçu sur stdin."""
import json
import sys
import wave

try:
    from piper_tts import PiperVoice
except ImportError:
    from piper import PiperVoice


def main():
    voice = PiperVoice.load(sys.argv[1])
    for line in sys.stdin:
        text, output = json.loads(line)
        with wave.open(output, "wb") as wav:
            voice.synthesize_wav(text, wav)
        print("OK", flush=True)


if __name__ == "__main__":
    main()
