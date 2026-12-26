"""Appairage et dialogue complet sur une connexion TLS locale."""
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import secrets
import socket
import ssl
import tempfile
import unittest
import wave
from unittest.mock import patch

from PIL import Image
import carte_wifi


class PairingTests(unittest.TestCase):
    def test_packet_fits_nvs_and_preserves_utf8(self):
        key = secrets.token_bytes(32)
        packet = carte_wifi.pairing_packet("192.168.1.7", "Réseau maison", "test", key)
        self.assertEqual(len(packet), 179)
        self.assertEqual(packet[:33].rstrip(b"\0").decode(), "Réseau maison")
        self.assertEqual(packet[98:114].rstrip(b"\0"), b"192.168.1.7")
        self.assertEqual(packet[114:-1], key.hex().encode())
        with self.assertRaises(ValueError):
            carte_wifi.pairing_packet("127.0.0.1", "test", "test", key)

    def test_key_survives_reconfiguration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "key"
            with patch.dict("os.environ", KUBIKO_CLE_CARTE=str(path)):
                self.assertEqual(carte_wifi.load_key(create=True), carte_wifi.load_key(create=True))
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)


@unittest.skipUnless(getattr(ssl, "HAS_PSK", False), "Python avec TLS-PSK requis")
class WiFiTests(unittest.TestCase):
    def test_button_echo_and_photo_over_tls(self):
        key = secrets.token_bytes(32)
        pcm = bytes(range(256)) * 16
        wav = io.BytesIO()
        with wave.open(wav, "wb") as audio:
            audio.setparams((1, 2, 16000, 0, "NONE", "PCM"))
            audio.writeframes(pcm)
        jpeg = io.BytesIO()
        Image.new("RGB", (320, 240)).save(jpeg, "JPEG")

        def device(address):
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE  # Authentification par la clé appairée
            context.maximum_version = ssl.TLSVersion.TLSv1_2
            context.set_ciphers("PSK-AES128-GCM-SHA256")
            context.set_psk_client_callback(lambda hint: (carte_wifi.IDENTITY, key))
            with socket.create_connection(address, timeout=5) as sock, \
                 context.wrap_socket(sock) as tls, tls.makefile("rb") as reader:
                self.assertEqual(reader.readline(), b"HELLO\n")
                tls.sendall(b"KUBIKO DFR1154 1\n")
                self.assertEqual(reader.readline(), b"WAIT\n")
                tls.sendall(b"TALK\n")
                self.assertEqual(reader.readline(), b"REC\n")
                tls.sendall(f"DATA {len(wav.getvalue())}\n".encode() + wav.getvalue())
                self.assertEqual(reader.readline(), b"PLAY 16000 4096\n")
                for offset in (0, 2048):
                    tls.sendall(b"NEXT 2048\n")
                    self.assertEqual(reader.read(2048), pcm[offset:offset + 2048])
                tls.sendall(b"OK\n")
                self.assertEqual(reader.readline(), b"PHOTO\n")
                tls.sendall(f"DATA {len(jpeg.getvalue())}\n".encode() + jpeg.getvalue())

        with socket.create_server(("127.0.0.1", 0)) as listener, \
             ThreadPoolExecutor(1) as worker, tempfile.TemporaryDirectory() as directory:
            listener.settimeout(5)
            ctx = carte_wifi.server_context(key)
            simulated = worker.submit(device, listener.getsockname())
            with carte_wifi.session(listener, ctx) as board:
                self.assertEqual(board.wait_for_button(), "")
                board.echo()
                path = Path(directory) / "test.jpg"
                board.save_photo(path)
                self.assertEqual(path.read_bytes(), jpeg.getvalue())
            simulated.result()
