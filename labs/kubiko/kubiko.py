#!/usr/bin/env python3
"""Kubiko : photo locale, questions de suivi et voix en option."""
import argparse
import base64
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import Request, urlopen

API = "http://127.0.0.1:11434/api/chat"
MODEL = "gemma3:4b"
PIPER_DIR = Path.home() / "kubiko-voix"
PIPER_VOICE = PIPER_DIR / "fr_FR-siwis-medium.onnx"
INSTRUCTIONS = (
    "Tu es Kubiko. Réponds en français, en deux phrases maximum. "
    "Appuie-toi sur la photo et la conversation. Si la photo ne permet pas "
    "d'identifier l'objet, demande une meilleure photo au lieu de deviner."
)


def ask(messages):
    data = json.dumps({"model": MODEL, "stream": False, "messages": messages})
    request = Request(API, data=data.encode(), headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=180) as response:
        answer = json.load(response)["message"]["content"]
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Le modèle n'a pas renvoyé de texte.")
    return answer.strip()


def write_piper_wav(answer, output):
    with TemporaryDirectory(dir=output.parent) as directory:
        wav = Path(directory) / "reponse.wav"
        subprocess.run(
            [PIPER_DIR / ".venv/bin/piper", "--model", PIPER_VOICE, "--output-file", wav],
            input=answer + "\n",
            encoding="utf-8",
            check=True,
        )
        wav.replace(output)


def play_wav(wav):
    try:
        subprocess.run(["paplay", wav.absolute()], check=True)
    except FileNotFoundError:
        print(f"paplay introuvable. WAV conservé dans {wav}.", file=sys.stderr)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Échec de la lecture avec paplay ({error}). WAV conservé dans {wav}.", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photo", type=Path, help="Fichier JPG ou PNG")
    voice = parser.add_mutually_exclusive_group()
    voice.add_argument("--voix", action="store_true", help="Lire les réponses avec eSpeak NG")
    voice.add_argument(
        "--piper", type=Path, metavar="WAV", help="Enregistrer la dernière réponse en WAV avec Piper"
    )
    parser.add_argument("--play", action="store_true", help="Jouer le WAV avec paplay après chaque réponse")
    args = parser.parse_args()
    if args.play and not args.piper:
        parser.error("--play nécessite --piper WAV")
    speaker = shutil.which("espeak-ng") if args.voix else None
    if args.voix and not speaker:
        print("eSpeak NG absent, poursuite sans voix.", file=sys.stderr)

    try:
        if args.photo.stat().st_size > 5 * 1024 * 1024:
            raise ValueError("Utilise une photo de 5 Mio maximum pour ce TP.")
        photo = base64.b64encode(args.photo.read_bytes()).decode("ascii")
        if not photo:
            raise ValueError("Le fichier photo est vide.")
    except (OSError, ValueError) as error:
        print(f"Photo inutilisable : {error}", file=sys.stderr)
        return 2

    messages = [{"role": "system", "content": INSTRUCTIONS}]
    print("Tape une question, ou Entrée pour quitter.")
    while True:
        try:
            question = input("Toi : ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not question:
            return 0
        message = {"role": "user", "content": question}
        if len(messages) == 1:
            message["images"] = [photo]
        print("👀 Kubiko réfléchit…", flush=True)
        start = time.perf_counter()
        try:
            answer = ask([*messages, message])
        except (URLError, OSError, ValueError, KeyError, TypeError) as error:
            print(f"Ollama : {error}. Vérifie le serveur et le modèle, puis réessaie.", file=sys.stderr)
            continue
        messages.extend([message, {"role": "assistant", "content": answer}])
        print(f"🙂 Kubiko ({time.perf_counter() - start:.2f} s) : {answer}", flush=True)
        if args.piper:
            try:
                write_piper_wav(answer, args.piper)
            except (OSError, subprocess.CalledProcessError) as error:
                print(f"Échec de la synthèse Piper ({error}).", file=sys.stderr)
                continue
            if args.play:
                play_wav(args.piper)
        elif speaker:
            subprocess.run([speaker, "-v", "fr", "--stdin"], input=answer, text=True, check=False)


if __name__ == "__main__":
    sys.exit(main())
