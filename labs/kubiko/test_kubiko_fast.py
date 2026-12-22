"""Chemin rapide sans LLM et langue de réponse (retour du test réel du 22/12/2026)."""
import unittest

import kubiko


class FastAnswerTests(unittest.TestCase):
    def test_greetings_answer_immediately_in_user_language(self):
        self.assertEqual(kubiko.fast_answer("Bonjour"), "Bonjour ! Je t'écoute.")
        self.assertEqual(kubiko.fast_answer("Hello"), "Hello! I'm listening.")
        self.assertIn("Salam", kubiko.fast_answer("Salam"))
        self.assertEqual(kubiko.fast_answer("Merci beaucoup"), "Avec plaisir !")
        self.assertEqual(kubiko.fast_answer("Thank you"), "You're welcome!")
        self.assertIn("très bien", kubiko.fast_answer("Comment ça va ?"))
        self.assertIn("great", kubiko.fast_answer("How are you?"))
        self.assertIn("Au revoir", kubiko.fast_answer("Au revoir"))

    def test_real_questions_still_go_to_the_model(self):
        self.assertIsNone(kubiko.fast_answer("Explique simplement Docker"))
        self.assertIsNone(kubiko.fast_answer("Bonjour, explique Docker"))
        self.assertIsNone(kubiko.fast_answer(""))

    def test_handle_request_uses_fast_path_without_llm(self):
        answer, context = kubiko.handle_request("Bonjour", web=False, force_web=False)
        self.assertEqual(answer, "Bonjour ! Je t'écoute.")
        self.assertEqual(context, "")

    def test_language_detection_defaults_to_french_when_ambiguous(self):
        self.assertEqual(kubiko.detect_language("Bonjour"), "fr")
        self.assertEqual(kubiko.detect_language("Hello there"), "en")
        self.assertEqual(kubiko.detect_language("Salam labas"), "darija")
        self.assertEqual(kubiko.detect_language("Kubiko"), "fr")  # jamais « incertain »

    def test_default_models_match_benchmark(self):
        config = kubiko.resolve_config({})
        self.assertEqual(config.text_model, "gemma3:4b")
        self.assertEqual(config.vision_model, "qwen3-vl:2b-instruct")
        shared = kubiko.resolve_config({}, model="autre:1b")
        self.assertEqual((shared.text_model, shared.vision_model), ("autre:1b", "autre:1b"))


if __name__ == "__main__":
    unittest.main()
