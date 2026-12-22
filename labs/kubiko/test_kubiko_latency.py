"""Tests hors ligne du routeur Kubiko et du benchmark.

Lancer depuis ce dossier :
    python3 -m unittest -v test_kubiko_latency.py
"""
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import kubiko  # noqa: E402


def load_benchmark():
    spec = importlib.util.spec_from_file_location("kubiko_benchmark", HERE / "benchmark.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


benchmark = load_benchmark()
CONFIG = kubiko.ModelConfig(text_model="texte-test", vision_model="vision-test")


class ConfigTests(unittest.TestCase):
    def test_defaults_keep_gemma_for_both_routes(self):
        config = kubiko.resolve_config({})
        self.assertEqual(config.text_model, "gemma3:4b")
        self.assertEqual(config.vision_model, "qwen3-vl:2b-instruct")  # défaut benchmark 22/12/2026
        self.assertEqual(config.num_ctx, kubiko.DEFAULT_NUM_CTX)
        self.assertEqual(config.num_predict, kubiko.DEFAULT_NUM_PREDICT)
        self.assertEqual(config.keep_alive, kubiko.DEFAULT_KEEP_ALIVE)

    def test_environment_and_cli_precedence(self):
        env = {
            "KUBIKO_MODEL": "modele-partage",
            "KUBIKO_TEXT_MODEL": "texte-env",
            "KUBIKO_VISION_MODEL": "vision-env",
            "KUBIKO_NUM_CTX": "4096",
            "KUBIKO_NUM_PREDICT": "96",
            "KUBIKO_KEEP_ALIVE": "-1",
        }
        config = kubiko.resolve_config(env)
        self.assertEqual((config.text_model, config.vision_model), ("texte-env", "vision-env"))
        self.assertEqual((config.num_ctx, config.num_predict, config.keep_alive), (4096, 96, -1))

        args = kubiko.build_parser().parse_args([
            "--text-model", "qwen3:1.7b",
            "--vision-model", "qwen3-vl:2b-instruct",
            "--num-ctx", "8192",
            "--num-predict", "128",
            "--keep-alive", "30m",
        ])
        config = kubiko.config_from_args(args, env)
        self.assertEqual(config.text_model, "qwen3:1.7b")
        self.assertEqual(config.vision_model, "qwen3-vl:2b-instruct")
        self.assertEqual((config.num_ctx, config.num_predict, config.keep_alive), (8192, 128, "30m"))

    def test_shared_model_and_invalid_limits(self):
        config = kubiko.resolve_config({}, model="un-seul-modele")
        self.assertEqual(config.text_model, config.vision_model)
        with self.assertRaises(ValueError):
            kubiko.resolve_config({"KUBIKO_NUM_CTX": "0"})
        with self.assertRaises(ValueError):
            kubiko.resolve_config({}, num_predict="beaucoup")


class RoutingTests(unittest.TestCase):
    def prepare(self, question, **kwargs):
        return kubiko.prepare_turn(question, config=CONFIG, messages=[], **kwargs)

    def test_text_question_uses_text_model_without_image(self):
        route, stored, turn = self.prepare("Explique-moi Docker simplement")
        self.assertEqual((route.kind, route.model, route.send_image), ("text", "texte-test", False))
        self.assertNotIn("images", stored)
        self.assertNotIn("images", turn[-1])

    def test_first_photo_question_uses_vision_directly(self):
        route, stored, turn = self.prepare("Et ça sert à quoi ?", photo="PHOTO_B64")
        self.assertEqual((route.kind, route.model, route.send_image), ("vision", "vision-test", True))
        self.assertEqual(turn[-1]["images"], ["PHOTO_B64"])
        self.assertNotIn("images", stored)

    def test_followup_after_description_does_not_resend_photo(self):
        messages = [
            {"role": "user", "content": "Qu’est-ce que tu vois ?"},
            {
                "role": "assistant",
                "content": "Je vois une télécommande noire.",
                "visual_description": True,
            },
        ]
        route, stored, turn = kubiko.prepare_turn(
            "Et ça sert à quoi ?", config=CONFIG, messages=messages, photo="PHOTO_B64"
        )
        self.assertEqual((route.kind, route.model, route.send_image), ("text", "texte-test", False))
        self.assertTrue(all("images" not in message for message in turn))
        self.assertIn("télécommande noire", turn[2]["content"])
        self.assertNotIn("images", stored)

    def test_explicit_new_visual_question_resends_current_image(self):
        messages = [{
            "role": "assistant",
            "content": "Je voyais un objet rouge.",
            "visual_description": True,
        }]
        route, _, turn = kubiko.prepare_turn(
            "De quelle couleur est cet objet ?",
            config=CONFIG,
            messages=messages,
            camera_images=[b"jpeg-vert"],
        )
        self.assertEqual(route.kind, "vision")
        self.assertEqual(len(turn[-1]["images"]), 1)
        self.assertTrue(all("images" not in message for message in turn[:-1]))

    def test_camera_conversation_does_not_send_captured_frames(self):
        route, _, turn = self.prepare(
            "Raconte-moi une blague", camera_images=[b"jpeg"]
        )
        self.assertEqual(route.kind, "text")
        self.assertNotIn("images", turn[-1])

    def test_writing_context_and_local_stay_on_text_route(self):
        for kwargs in (
            {"context": "Note locale"},
            {"local": True},
        ):
            route, _, turn = self.prepare("Regarde cette photo", photo="PHOTO_B64", **kwargs)
            self.assertEqual(route.kind, "text")
            self.assertNotIn("images", turn[-1])
        route, _, turn = self.prepare("Résume cette photo", photo="PHOTO_B64")
        self.assertEqual(route.kind, "text")
        self.assertNotIn("images", turn[-1])

    def test_visual_question_skips_web_classification(self):
        with mock.patch.object(kubiko.personal, "handle", return_value=None), \
                mock.patch.object(kubiko.personal, "context_for", return_value=""):
            answer, context = kubiko.handle_request(
                "Regarde cette photo", web=True, force_web=False,
                ask_fn=mock.Mock(side_effect=AssertionError("classification inutile")),
            )
        self.assertIsNone(answer)
        self.assertEqual(context, "")

    def test_visual_question_without_image_asks_instead_of_inventing(self):
        route, _, turn = self.prepare("Qu’est-ce que tu vois ?")
        self.assertEqual(route.kind, "text")
        self.assertIn("Aucune image n’est disponible", turn[0]["content"])


class FakeResponse:
    def __init__(self, payload=None, lines=()):
        self.status = 200
        self.payload = payload
        self.lines = list(lines)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, _size=-1):
        return json.dumps(self.payload).encode()

    def __iter__(self):
        return iter(self.lines)


class FakeConnection:
    bodies = []

    def __init__(self, *_args, **_kwargs):
        self.path = None

    def request(self, _method, path, body=None, headers=None):
        self.path = path
        self.bodies.append((path, json.loads(body)))

    def getresponse(self):
        if self.path == "/api/show":
            return FakeResponse({"model_info": {"general.architecture": "test"}})
        return FakeResponse(lines=[
            json.dumps({"message": {"content": "Bonjour. "}, "done": False}).encode(),
            json.dumps({"message": {"content": "Je vais bien."}, "done": True}).encode(),
        ])

    def close(self):
        pass


class AskTests(unittest.TestCase):
    def setUp(self):
        FakeConnection.bodies = []
        kubiko._VERIFIED_LOCAL_MODELS.clear()

    def test_ask_sends_selected_model_limits_and_keep_alive(self):
        config = kubiko.ModelConfig(
            text_model="texte-test", vision_model="vision-test",
            num_ctx=4096, num_predict=96, keep_alive="30m",
        )
        with mock.patch.object(kubiko, "HTTPConnection", FakeConnection):
            answer = kubiko.ask(
                [{"role": "user", "content": "Salut"}],
                model=config.vision_model,
                config=config,
            )
            kubiko.ask(
                [{"role": "user", "content": "Encore"}],
                model=config.vision_model,
                config=config,
            )
        self.assertEqual(answer, "Bonjour. Je vais bien.")
        show_calls = [body for path, body in FakeConnection.bodies if path == "/api/show"]
        chat_calls = [body for path, body in FakeConnection.bodies if path == "/api/chat"]
        self.assertEqual(show_calls, [{"model": "vision-test"}])  # vérification cachée
        self.assertEqual(chat_calls[0]["model"], "vision-test")
        self.assertEqual(chat_calls[0]["keep_alive"], "30m")
        self.assertEqual(chat_calls[0]["options"], {"num_ctx": 4096, "num_predict": 96})

    def test_whisper_is_created_once_until_cache_is_cleared(self):
        kubiko.clear_whisper_cache()
        try:
            with mock.patch.object(kubiko, "_create_whisper_model", return_value=object()) as create:
                first = kubiko.load_whisper()
                second = kubiko.load_whisper()
                self.assertIs(first, second)
                create.assert_called_once_with()
                kubiko.clear_whisper_cache()
                kubiko.load_whisper()
                self.assertEqual(create.call_count, 2)
        finally:
            kubiko.clear_whisper_cache()


class BenchmarkTests(unittest.TestCase):
    def test_parse_models_deduplicates(self):
        self.assertEqual(
            benchmark.parse_models(["gemma3:4b,qwen3:1.7b", "gemma3:4b"]),
            ["gemma3:4b", "qwen3:1.7b"],
        )

    def test_consume_stream_reports_first_text_and_total(self):
        times = iter([10.25, 10.80])
        lines = [
            json.dumps({"message": {"content": ""}, "done": False}),
            json.dumps({"message": {"content": "Bonjour"}, "done": False}),
            json.dumps({"message": {"content": " !"}, "done": True}),
        ]
        first, total, answer = benchmark.consume_stream(
            lines, clock=lambda: next(times), started=10.0
        )
        self.assertAlmostEqual(first, 0.25)
        self.assertAlmostEqual(total, 0.80)
        self.assertEqual(answer, "Bonjour !")

    def test_mock_collection_and_summary_exclude_warmup(self):
        args = benchmark.build_parser().parse_args([
            "--models", "gemma3:4b,qwen3:1.7b",
            "--runs", "2", "--warmup", "1", "--mock",
        ])
        results = benchmark.collect_results(
            benchmark.parse_models(args.models), ["Prompt"], None, args
        )
        self.assertEqual(len(results), 6)
        summary = benchmark.summarize(results)
        self.assertEqual(len(summary), 2)
        self.assertTrue(all(row["runs"] == 2 and row["errors"] == 0 for row in summary))

    def test_dry_run_does_not_contact_ollama(self):
        with mock.patch.object(benchmark, "collect_results") as collect:
            code = benchmark.main(["--models", "gemma3:4b", "--dry-run"])
        self.assertEqual(code, 0)
        collect.assert_not_called()

    def test_request_body_contains_image_and_limits(self):
        args = benchmark.build_parser().parse_args([
            "--models", "vision-test", "--num-ctx", "4096", "--num-predict", "64",
        ])
        body = benchmark.request_body("vision-test", "Tu vois quoi ?", "IMAGE_B64", args)
        self.assertEqual(body["messages"][-1]["images"], ["IMAGE_B64"])
        self.assertEqual(body["options"], {"num_ctx": 4096, "num_predict": 64})
        self.assertEqual(body["keep_alive"], "10m")


if __name__ == "__main__":
    unittest.main()
