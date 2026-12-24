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
        line = self.port.read_until(b"\n", 96)
        if not line.endswith(b"\n"):
            raise BoardError("Réponse USB incomplète. Reconnecte la carte.")
        text = line.strip().decode("ascii", errors="replace")
        if text.startswith("ERR "):
            raise DeviceError(text)
        return text

    def blob(self, command, limit):
        self.command(command)
        header = self.line()
        prefix, _, size = header.partition(" ")
        if prefix != "DATA" or not size.isdecimal() or not 0 < int(size) <= limit:
            raise BoardError(f"En-tête USB inattendu : {header!r}")
        data = self.port.read(int(size))
        if len(data) != int(size):
            raise BoardError("Transfert USB interrompu.")
        return data

    def record(self):
        return self.blob("REC", 200_000)

    def capture(self):
        return self.blob("PHOTO", 512_000)

    def play(self, wav):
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
                    raise BoardError("Bloc audio USB inattendu.")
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
