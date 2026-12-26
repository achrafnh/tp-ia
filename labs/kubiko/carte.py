"""Transport USB CDC du firmware DFR1154. Un seul échange à la fois."""
import io
import time
import wave
from contextlib import contextmanager

CHUNK = 2048


class BoardError(RuntimeError):
    pass


class DeviceError(BoardError):
    """La carte a répondu et reste synchronisée."""


class Board:
    def __init__(self, port):
        self.port = port

    def command(self, command):
        self.port.write((command + "\n").encode("ascii"))

    def line(self):
        import re
        import time

        deadline = time.monotonic() + 30

        while time.monotonic() < deadline:
            raw = self.port.read_until(b"\n", 1024)

            if not raw:
                raise BoardError("Timeout ESP32")

            if not raw.startswith(b"NEXT "):
                print(f"[SERIAL RX] {raw[:200]!r}", flush=True)

            if not raw.endswith(b"\n"):
                raise BoardError("Trame serie incomplete")

            text = raw.decode("ascii", errors="replace").strip()

            if not text:
                continue

            if re.match(r"^[EWIDV]\s+\(\d+\)", text):
                continue

            if text.startswith("ERR "):
                raise DeviceError(text)

            return text

        raise BoardError("Timeout protocole ESP32")

    def blob(self, command, limit):
        self.command(command)
        header = self.line()
        prefix, _, size = header.partition(" ")
        if prefix != "DATA" or not size.isdecimal() or not 0 < int(size) <= limit:
            raise BoardError(f"En-tête inattendu : {header!r}")
        data = self.port.read(int(size))
        if len(data) != int(size):
            raise BoardError("Transfert interrompu.")
        return data


    def wait_for_wake(self):
        previous_timeout = self.port.timeout
        self.port.timeout = 1
        pending = bytearray()

        try:
            self.command("WAKE")
            print("Kubiko en veille : dis Hi ESP...", flush=True)

            while True:
                raw = self.port.readline()

                if not raw:
                    continue

                pending.extend(raw)

                if not raw.endswith(b"\n"):
                    continue

                response = pending.decode(
                    "ascii", errors="replace"
                ).strip()
                pending.clear()

                if response.startswith("ERR "):
                    raise BoardError(response)

                if response == "TALK":
                    print("Activation detectee !", flush=True)
                    return ""

        finally:
            self.port.timeout = previous_timeout

    def record(self):
        return self.blob("REC", 200_000)

    def capture(self):
        return self.blob("PHOTO", 512_000)

    def save_photo(self, path):
        from PIL import Image

        data = self.capture()
        with Image.open(io.BytesIO(data)) as image:
            if image.format != "JPEG":
                raise BoardError("La caméra doit fournir un JPEG.")
            image.load()
            width, height = image.size
        with path.open("xb") as out:
            out.write(data)
        print(f"Image reçue : {width} × {height} pixels, {path}")

    def play(self, wav):
        import numpy as np

        # Kubiko : normalisation automatique du volume
        with wave.open(wav, "rb") as source:
            params = source.getparams()

            if (source.getnchannels(), source.getsampwidth()) != (1, 2):
                raise BoardError("WAV PCM mono 16 bits requis.")

            samples = np.frombuffer(
                source.readframes(source.getnframes()),
                dtype="<i2"
            ).astype(np.float32)

        if samples.size:
            samples -= samples.mean()
            peak = np.max(np.abs(samples))

            if peak >= 32:
                gain = 32767.0 / peak
                samples = np.clip(samples * gain, -32768, 32767)

        normalized = io.BytesIO()

        with wave.open(normalized, "wb") as output:
            output.setparams(params)
            output.writeframes(samples.astype("<i2").tobytes())

        normalized.seek(0)
        wav = normalized

        with wave.open(wav, "rb") as audio:
            if (audio.getnchannels(), audio.getsampwidth()) != (1, 2):
                raise BoardError("La carte attend un WAV PCM mono 16 bits.")
            size = audio.getnframes() * 2
            rate = audio.getframerate()
            if not 0 < size <= 8 * 1024 * 1024 or not 8000 <= rate <= 48000:
                raise BoardError("Durée ou fréquence audio hors limites.")
            self.command(f"PLAY {rate} {size}")
            while size:
                count = min(CHUNK, size)
                if self.line() != f"NEXT {count}":
                    raise BoardError("Bloc audio inattendu.")
                data = audio.readframes(count // 2)
                if len(data) != count:
                    raise BoardError("WAV tronqué.")
                self.port.write(data)
                size -= count
            if self.line() != "OK":
                raise BoardError("Lecture non confirmée.")

    def echo(self):
        print("Parle pendant les cinq secondes où le voyant est allumé.", flush=True)
        self.play(io.BytesIO(self.record()))


@contextmanager
def connect(device):
    import serial

    with serial.Serial(device, 115200, timeout=1, write_timeout=5, exclusive=True) as port:
        board = Board(port)
        for _ in range(5):
            port.reset_input_buffer()
            board.command("HELLO")
            if port.read_until(b"\n", 96).strip() == b"KUBIKO DFR1154 1":
                break
            time.sleep(0.2)
        else:
            raise BoardError("Firmware Kubiko DFR1154 introuvable sur ce port.")
        port.timeout = 15
        yield board
