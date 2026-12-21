"""Tests hors ligne voix/latence : clause TTS, normalisation, VAD, timings, erreurs.

    python3 -m unittest -v test_kubiko_voice.py
"""
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import kubiko  # noqa: E402


class SpeechChunkTests(unittest.TestCase):
    def test_complete_sentence_wins(self):
        self.assertEqual(
            kubiko.first_speech_chunk("Bonjour Achraf. Je vais très bien merci"),
            "Bonjour Achraf.",
        )

    def test_long_clause_starts_before_sentence_end(self):
        partial = "Je vois une télécommande noire posée sur la table, et elle semble"
        self.assertEqual(
            kubiko.first_speech_chunk(partial),
            "Je vois une télécommande noire posée sur la table,",
        )

    def test_short_clause_waits_for_more_tokens(self):
        self.assertIsNone(kubiko.first_speech_chunk("Oui, je vois"))
        self.assertIsNone(kubiko.first_speech_chunk("En cours de génération"))

    def test_decimal_and_abbreviation_do_not_cut(self):
        self.assertIsNone(kubiko.first_speech_chunk("Le prix est de 3."))
        self.assertIsNone(kubiko.first_speech_chunk("M. Nhaila arrive"))


class NormalizeTests(unittest.TestCase):
    def test_markdown_emoji_and_units(self):
        spoken = kubiko.normalize_for_speech(
            "🙂 **Résultat** : 25 °C, 80 % d’humidité, voir https://example.com/x"
        )
        self.assertNotIn("🙂", spoken)
        self.assertNotIn("*", spoken)
        self.assertIn("25 degrés", spoken)
        self.assertIn("80 pour cent", spoken)
        self.assertIn("lien", spoken)

    def test_abbreviations_and_time(self):
        spoken = kubiko.normalize_for_speech("M. Nhaila et Mme Martin à 14h30, ex. demain")
        self.assertIn("Monsieur Nhaila", spoken)
        self.assertIn("Madame Martin", spoken)
        self.assertIn("14 heures 30", spoken)
        self.assertIn("par exemple demain", spoken)

    def test_display_text_unchanged_by_normalization(self):
        original = "**Bonjour** 🙂"
        kubiko.normalize_for_speech(original)
        self.assertEqual(original, "**Bonjour** 🙂")


def pcm_frame(amplitude, samples=320):
    return struct.pack(f"<{samples}h", *([amplitude] * samples))


class VadTests(unittest.TestCase):
    def test_rms_of_silence_and_loud_frame(self):
        self.assertEqual(kubiko.pcm_rms(pcm_frame(0)), 0.0)
        self.assertAlmostEqual(kubiko.pcm_rms(pcm_frame(16384)), 0.5, places=2)

    def test_stops_after_silence_following_speech(self):
        detector = kubiko.SilenceDetector(kubiko.RecordConfig(silence_ms=800))
        stopped_at = None
        for index in range(200):  # trames de 20 ms
            rms = 0.2 if 10 <= index < 60 else 0.0  # parole de 0,2 s à 1,2 s
            if detector.feed(rms, 0.02):
                stopped_at = detector.elapsed
                break
        self.assertIsNotNone(stopped_at)
        self.assertAlmostEqual(stopped_at, 2.0, delta=0.05)  # 1,2 + 0,8 silence
        self.assertAlmostEqual(detector.last_speech_at, 1.2, delta=0.05)

    def test_no_speech_and_max_duration_bounds(self):
        quiet = kubiko.SilenceDetector(kubiko.RecordConfig(no_speech_seconds=6))
        self.assertFalse(any(quiet.feed(0.0, 0.02) for _ in range(295)))
        self.assertTrue(any(quiet.feed(0.0, 0.02) for _ in range(10)))
        loud = kubiko.SilenceDetector(kubiko.RecordConfig(max_seconds=3))
        self.assertTrue(any(loud.feed(0.5, 0.02) for _ in range(200)))

    def test_capture_pcm_trims_trailing_silence(self):
        frames = [pcm_frame(0)] * 10 + [pcm_frame(8000)] * 50 + [pcm_frame(0)] * 100
        process = mock.Mock()
        process.stdout = io.BytesIO(b"".join(frames))
        process.poll.return_value = 0
        config = kubiko.RecordConfig(silence_ms=800)
        pcm, _end, speech_offset, _started = kubiko.capture_pcm(
            None, config, popen=lambda *a, **k: process
        )
        self.assertAlmostEqual(speech_offset, 1.2, delta=0.05)
        self.assertLessEqual(len(pcm) / (kubiko.SAMPLE_RATE * 2), 1.55)

    def test_record_config_env_and_no_vad(self):
        config = kubiko.resolve_record_config(
            {"KUBIKO_VAD": "0", "KUBIKO_SILENCE_MS": "600", "KUBIKO_RECORD_MAX_SECONDS": "9"}
        )
        self.assertFalse(config.vad)
        self.assertEqual((config.silence_ms, config.max_seconds), (600, 9.0))
        args = kubiko.build_parser().parse_args(["--no-vad", "--silence-ms", "500"])
        self.assertFalse(kubiko.record_config_from_args(args, {}).vad)


class TimingsTests(unittest.TestCase):
    def test_durations_relative_to_speech_end_and_jsonl_without_content(self):
        timings = kubiko.TurnTimings(route="vision", model="vision-test", images=1)
        timings.mark("speech_end", 100.0)
        timings.mark("transcribed", 100.4)
        timings.mark("first_token", 102.0)
        timings.mark("first_sound", 102.6)
        self.assertEqual(timings.durations()["first_sound"], 2.6)
        self.assertIn("first_token 2.00 s", timings.summary())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "timings.jsonl"
            timings.append_jsonl(path)
            record = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(record["route"], "vision")
        self.assertNotIn("question", record)
        self.assertNotIn("answer", record)


class OllamaErrorTests(unittest.TestCase):
    def setUp(self):
        kubiko._VERIFIED_LOCAL_MODELS.clear()

    def test_connection_refused_is_actionable(self):
        class Refused:
            def __init__(self, *a, **k):
                pass

            def request(self, *a, **k):
                raise ConnectionRefusedError("refused")

            def close(self):
                pass

        with mock.patch.object(kubiko, "HTTPConnection", Refused):
            with self.assertRaises(kubiko.OllamaError) as caught:
                kubiko.ask([{"role": "user", "content": "Salut"}])
        self.assertIn("ollama serve", str(caught.exception))

    def test_missing_model_suggests_pull(self):
        connection = mock.Mock()
        response = mock.Mock(status=404)
        response.read.return_value = b'{"error":"model not found"}'
        response.__enter__ = mock.Mock(return_value=response)
        response.__exit__ = mock.Mock(return_value=False)
        connection.getresponse.return_value = response
        with self.assertRaises(kubiko.OllamaError) as caught:
            kubiko.ollama_request(connection, "/api/show", {"model": "qwen3:1.7b"})
        self.assertIn("ollama pull qwen3:1.7b", str(caught.exception))

    def test_first_token_and_clause_callbacks(self):
        lines = [
            json.dumps({"message": {"content": "Je vois une télécommande noire posée sur la table, "},
                        "done": False}).encode(),
            json.dumps({"message": {"content": "et elle est éteinte."}, "done": True}).encode(),
        ]

        class Response:
            status = 200

            def __init__(self, payload=None):
                self.payload = payload

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, _n=-1):
                return json.dumps(self.payload).encode()

            def __iter__(self):
                return iter(lines)

        class Connection:
            def __init__(self, *a, **k):
                self.path = None

            def request(self, _m, path, body=None, headers=None):
                self.path = path

            def getresponse(self):
                return Response({"model_info": {"general.architecture": "test"}}) if self.path == "/api/show" else Response()

            def close(self):
                pass

        chunks, tokens = [], []
        with mock.patch.object(kubiko, "HTTPConnection", Connection):
            answer = kubiko.ask(
                [{"role": "user", "content": "Tu vois quoi ?"}],
                on_first_sentence=chunks.append,
                on_first_token=lambda: tokens.append(True),
            )
        self.assertIn("télécommande", answer)
        self.assertEqual(chunks, ["Je vois une télécommande noire posée sur la table,"])
        self.assertEqual(tokens, [True])


if __name__ == "__main__":
    unittest.main()
