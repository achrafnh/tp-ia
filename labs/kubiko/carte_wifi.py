"""Appairage USB et accueil d'une DFR1154 sur le serveur IA."""
import getpass
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import ssl
import struct
import sys
from contextlib import contextmanager

if __package__:
    from .carte import Board, BoardError
else:
    from carte import Board, BoardError

PORT = 8465
IDENTITY = "kubiko-dfr1154"


def key_file():
    return Path(os.environ.get("KUBIKO_CLE_CARTE", "~/.config/kubiko/dfr1154.key")).expanduser()


def load_key(create=False):
    path = key_file()
    if create:
        path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "wb") as out:
                out.write(secrets.token_bytes(32))
    key = path.read_bytes()
    if len(key) != 32:
        raise BoardError(f"Clé d’appairage invalide dans {path}.")
    return key


def pairing_packet(host, ssid, password, key):
    ip = ipaddress.IPv4Address(host)
    if ip.is_unspecified or ip.is_loopback or ip.is_multicast:
        raise ValueError("Indique l’adresse IPv4 du serveur accessible depuis la carte.")
    ssid, password = ssid.encode(), password.encode()
    if not 1 <= len(ssid) <= 32 or len(password) > 64 or b"\0" in ssid + password:
        raise ValueError("SSID ou mot de passe Wi-Fi invalide.")
    return struct.pack("33s65s16s65s", ssid, password, str(ip).encode(), key.hex().encode())


def provision(board, host):
    ssid = input("Nom du Wi-Fi 2,4 GHz : ")
    password = getpass.getpass("Mot de passe Wi-Fi : ")
    packet = pairing_packet(host, ssid, password, load_key(create=True))
    board.command("WIFI1")
    if board.line() != "CONFIG":
        raise BoardError("Mets à jour le firmware pour configurer le Wi-Fi.")
    board.port.write(packet)
    if board.line() != "OK":
        raise BoardError("Appairage non confirmé.")


class NetworkPort:
    def __init__(self, sock, reader):
        self.sock = sock
        self.reader = reader

    def read_until(self, delimiter, limit):
        return self.reader.readline(limit)

    def read(self, count):
        return self.reader.read(count)

    def write(self, data):
        self.sock.sendall(data)


class WirelessBoard(Board):
    def wait_for_button(self):
        self.command("WAIT")
        self.port.sock.settimeout(None)
        try:
            if self.line() != "TALK":
                raise BoardError("Signal du bouton BOOT inattendu.")
        finally:
            self.port.sock.settimeout(15)
        return ""


def server_context(key):
    if not getattr(ssl, "HAS_PSK", False):
        raise BoardError("Le serveur Wi-Fi nécessite Python 3.13+ avec TLS-PSK.")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.maximum_version = ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.set_ciphers("PSK-AES128-GCM-SHA256")
    ctx.set_psk_server_callback(lambda identity: key if identity == IDENTITY else b"")
    return ctx


@contextmanager
def session(listener, context):
    conn, _ = listener.accept()
    with conn:
        conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        if hasattr(socket, "TCP_KEEPIDLE"):
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 30)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 10)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
        conn.settimeout(5)
        with context.wrap_socket(conn, server_side=True) as tls, tls.makefile("rb") as reader:
            tls.settimeout(15)
            board = WirelessBoard(NetworkPort(tls, reader))
            board.command("HELLO")
            if board.line() != "KUBIKO DFR1154 1":
                raise BoardError("Version de protocole inconnue.")
            yield board


def serve(address, converse):
    ctx = server_context(load_key())
    with socket.create_server((address, PORT)) as listener:
        print(f"En attente de la DFR1154 sur {address}:{PORT}. Ctrl+C pour arrêter.", flush=True)
        while True:
            try:
                with session(listener, ctx) as board:
                    print("Carte connectée. Appuie sur BOOT pour parler.", flush=True)
                    result = converse(board)
                    if result == 0:
                        return 0
            except (OSError, BoardError) as error:
                print(f"Connexion carte interrompue ({error}). En attente.", file=sys.stderr)
