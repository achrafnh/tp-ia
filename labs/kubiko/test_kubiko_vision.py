"""Vision rapide et sans refus : prompt, image réduite, garde-fou.

Régression du 22/12/2026 : « Tu veux prendre une photo de moi ? » capturait
bien la webcam, mais Qwen répondait « Je ne peux pas prendre de photo… »
après 22 s (frame pleine résolution, question brute, contexte 8192).
"""
import base64
import unittest

import kubiko


class VisionPromptTest(unittest.TestCase):
    def test_photo_request_becomes_direct_description_order(self):
        prompt = kubiko.vision_user_prompt("Tu veux prendre une photo de moi ?")
        self.assertIn("photo", prompt)
        self.assertIn("Décris directement", prompt)
        self.assertIn("deux phrases", prompt)
        self.assertIn("sans dire que tu ne peux pas prendre de photo", prompt)

    def test_prepare_turn_sends_vision_prompt_not_raw_question(self):
        route, stored, turn = kubiko.prepare_turn(
            "Tu veux prendre une photo de moi ?",
            config=kubiko.resolve_config({}), messages=[],
            camera_images=[b"jpeg"])
        self.assertEqual(route.kind, "vision")
        self.assertTrue(turn[-1].get("images"))
        self.assertIn("Décris directement", turn[-1]["content"])
        # L'historique stocké garde la vraie phrase de la personne.
        self.assertEqual(stored["content"], "Tu veux prendre une photo de moi ?")
        # Le système dit que la photo est déjà capturée.
        self.assertIn("DÉJÀ capturée", turn[0]["content"])
        self.assertIn("Ne dis JAMAIS", turn[0]["content"])

    def test_vision_turn_trims_history(self):
        messages = [{"role": "user", "content": f"q{i}"} for i in range(10)]
        _route, _stored, turn = kubiko.prepare_turn(
            "Regarde ça", config=kubiko.resolve_config({}),
            messages=messages, camera_images=[b"jpeg"])
        self.assertLessEqual(len(turn), 1 + 4 + 1)


class ShrinkImageTest(unittest.TestCase):
    def _large_jpeg(self):
        import io

        from PIL import Image
        buffer = io.BytesIO()
        Image.new("RGB", (1920, 1080), (200, 30, 30)).save(
            buffer, "JPEG", quality=95)
        return buffer.getvalue()

    def test_shrink_reduces_large_image(self):
        import io

        from PIL import Image
        data = self._large_jpeg()
        shrunk = kubiko.shrink_image_bytes(data)
        self.assertEqual(Image.open(io.BytesIO(shrunk)).width,
                         kubiko.MAX_IMAGE_WIDTH)
        self.assertLess(len(shrunk), len(data))

    def test_shrink_keeps_garbage_unchanged(self):
        self.assertEqual(kubiko.shrink_image_bytes(b"pas-une-image"),
                         b"pas-une-image")
        self.assertEqual(kubiko.shrink_image_bytes(b""), b"")

    def test_prepare_turn_shrinks_camera_image(self):
        import io

        from PIL import Image
        _route, _stored, turn = kubiko.prepare_turn(
            "Regarde ça", config=kubiko.resolve_config({}), messages=[],
            camera_images=[self._large_jpeg()])
        sent = base64.b64decode(turn[-1]["images"][0])
        self.assertLessEqual(Image.open(io.BytesIO(sent)).width,
                             kubiko.MAX_IMAGE_WIDTH)


class VisionRefusalGuardTest(unittest.TestCase):
    REFUSAL = ("Je ne peux pas prendre de photo, mais je peux t'aider à "
               "comprendre l'image. Tu veux me dire ce que tu voyais ?")

    def test_refusal_detected(self):
        self.assertTrue(kubiko.is_vision_refusal(self.REFUSAL))
        self.assertTrue(kubiko.is_vision_refusal(
            "I can't take a photo, but I can help."))
        self.assertFalse(kubiko.is_vision_refusal(
            "Je vois un homme avec des lunettes devant un écran."))

    def test_refusal_retried_once_then_description(self):
        answers = iter([self.REFUSAL,
                        "Je vois un homme avec des lunettes, devant son écran."])
        calls = []

        def ask_once(messages):
            calls.append(messages)
            return next(answers)

        messages = [{"role": "user", "content": "prompt", "images": ["x"]}]
        answer = kubiko.ask_vision_guarded(
            messages, ask_once, "Tu veux prendre une photo de moi ?")
        self.assertEqual(len(calls), 2)
        self.assertIn("lunettes", answer)
        # La relance garde l'image et durcit la consigne.
        self.assertEqual(calls[1][-1].get("images"), ["x"])
        self.assertIn("décris-la directement", calls[1][-1]["content"])

    def test_persistent_refusal_replaced_by_fallback(self):
        answer = kubiko.ask_vision_guarded(
            [{"role": "user", "content": "prompt", "images": ["x"]}],
            lambda messages: self.REFUSAL,
            "Tu veux prendre une photo de moi ?")
        self.assertNotIn("je ne peux pas prendre de photo", answer.lower())
        self.assertIn("Rapproche", answer)

    def test_good_answer_not_retried(self):
        calls = []
        answer = kubiko.ask_vision_guarded(
            [{"role": "user", "content": "prompt", "images": ["x"]}],
            lambda messages: calls.append(1) or "Je vois un chat orange.",
            "Regarde ça")
        self.assertEqual((answer, len(calls)), ("Je vois un chat orange.", 1))


class VisionLimitsTest(unittest.TestCase):
    def test_vision_limits_are_small(self):
        self.assertLessEqual(kubiko.VISION_NUM_CTX, 4096)
        self.assertLessEqual(kubiko.VISION_NUM_PREDICT, 80)
        self.assertLessEqual(kubiko.MAX_IMAGE_WIDTH, 640)


if __name__ == "__main__":
    unittest.main()
