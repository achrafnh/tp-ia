"""Protocole USB et intégration du périphérique au routeur de Kubiko."""
import io
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock, patch

from carte import Board, BoardError
import kubiko


class USBTests(unittest.TestCase):
    def test_echo_returns_the_same_samples_in_chunks(self):
        wav = io.BytesIO()
        pcm = bytes(range(256)) * 12
        with wave.open(wav, "wb") as audio:
            audio.setparams((1, 2, 16000, 0, "NONE", "PCM"))
            audio.writeframes(pcm)
        port = Mock()
        port.read.return_value = wav.getvalue()
        port.read_until.side_effect = [
            f"DATA {len(wav.getvalue())}\n".encode(), b"NEXT 2048\n", b"NEXT 1024\n", b"OK\n",
        ]
        Board(port).echo()
        self.assertEqual([c.args[0] for c in port.write.call_args_list],
                         [b"REC\n", b"PLAY 16000 3072\n", pcm[:2048], pcm[2048:]])

    def test_incomplete_photo_is_reported(self):
        port = Mock()
        port.read_until.return_value = b"DATA 30\n"
        port.read.return_value = b"x"
        with self.assertRaises(BoardError):
            Board(port).capture()

    def test_board_conversation_captures_only_for_visual_turn(self):
        args = kubiko.build_parser().parse_args([])
        board = Mock()
        board.capture.return_value = b"jpeg"
        with patch("builtins.input", side_effect=["Salut", "Prends une photo", "/quitter"]), \
             patch.object(kubiko, "warm_up_models"), \
             patch.object(kubiko, "ask", return_value="Un livre.") as ask, \
             patch.object(kubiko, "capture_webcam_frame", side_effect=AssertionError), \
             patch.object(kubiko, "write_piper_wav"):
            kubiko.converse(args, board=board, piper_output=Path("test.wav"))
        board.capture.assert_called_once()
        self.assertIn("images", ask.call_args.args[0][-1])
        self.assertEqual(board.play.call_count, 2)
