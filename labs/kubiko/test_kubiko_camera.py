"""Vision sans fichier photo : capture webcam fraîche sur question visuelle."""
import unittest

import kubiko


class ResolveVisualImagesTest(unittest.TestCase):
    def test_visual_question_captures_fresh_frame(self):
        calls = []
        images, error = kubiko.resolve_visual_images(
            "Regarde ça, qu'est-ce que tu vois ?",
            capture_fn=lambda: calls.append(1) or b"jpeg-frais")
        self.assertEqual(images, [b"jpeg-frais"])
        self.assertIsNone(error)
        self.assertEqual(len(calls), 1)

    def test_text_question_never_captures(self):
        def forbidden():
            raise AssertionError("capture interdite sur question texte")
        images, error = kubiko.resolve_visual_images(
            "Explique Docker en une phrase.", capture_fn=forbidden)
        self.assertEqual((images, error), ([], None))

    def test_photo_argument_stays_optional_and_wins(self):
        images, error = kubiko.resolve_visual_images(
            "Qu'est-ce que tu vois ?", photo="base64-photo",
            capture_fn=lambda: (_ for _ in ()).throw(AssertionError("pas de capture")))
        self.assertEqual((images, error), ([], None))

    def test_missing_camera_speaks_clear_error_without_crashing(self):
        def broken():
            raise kubiko.CameraUnavailable("occupée")
        images, error = kubiko.resolve_visual_images(
            "Regarde ça, qu'est-ce que tu vois ?", capture_fn=broken)
        self.assertEqual(images, [])
        self.assertIn("webcam", error)

    def test_no_camera_flag_never_captures(self):
        images, error = kubiko.resolve_visual_images(
            "What do you see?", camera_enabled=False,
            capture_fn=lambda: (_ for _ in ()).throw(AssertionError("pas de capture")))
        self.assertEqual(images, [])
        self.assertIn("webcam", error)

    def test_captured_frame_routes_to_vision_default(self):
        config = kubiko.resolve_config({})
        images, error = kubiko.resolve_visual_images(
            "Regarde ça, qu'est-ce que tu vois ?", capture_fn=lambda: b"jpeg")
        self.assertIsNone(error)
        route, _message, turn = kubiko.prepare_turn(
            "Regarde ça, qu'est-ce que tu vois ?", config=config, messages=[],
            camera_images=images)
        self.assertEqual((route.kind, route.model), ("vision", "qwen3-vl:2b-instruct"))
        self.assertTrue(turn[-1].get("images"))


if __name__ == "__main__":
    unittest.main()


class VisualPhrasingTest(unittest.TestCase):
    """Formulations parlées qui doivent déclencher capture + vision.

    Régression du 22/12/2026 : « prends une photo » partait au modèle texte.
    """

    def test_photo_requests_trigger_vision(self):
        for phrase in (
            "Prends une photo", "Fais une photo", "Photo", "Regarde",
            "Tu peux prendre une photo ?", "Capture une image",
            "Allume la caméra", "Je veux une photo", "Une photo s'il te plaît",
            "Prends-moi en photo", "Photographie-moi", "Montre-moi",
            "Je te montre ça", "Décris ce que tu vois", "C'est quoi ça ?",
            "Take a photo", "Regarde ça, qu'est-ce que tu vois ?",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(kubiko.is_visual_question(phrase))

    def test_photo_request_captures_and_routes_vision(self):
        calls = []
        images, error = kubiko.resolve_visual_images(
            "Prends une photo", capture_fn=lambda: calls.append(1) or b"jpeg")
        self.assertEqual((images, error, len(calls)), ([b"jpeg"], None, 1))
        route = kubiko.choose_route(
            "Prends une photo", config=kubiko.resolve_config({}),
            has_camera_image=True)
        self.assertEqual(route.kind, "vision")

    def test_text_questions_about_photo_never_capture(self):
        for phrase in (
            "Explique Docker en une phrase.", "Combien coûte une photo ?",
            "C'est quoi une photo ?", "Comment prendre une bonne photo ?",
            "Montre-moi comment faire un gâteau", "Regarde comment installer Docker",
            "Ne prends pas de photo", "N’allume pas la caméra", "Don't take a photo",
            "Quelle est l'histoire de la photographie ?",
            "Bonjour", "Quel temps fait-il ?",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(kubiko.is_visual_question(phrase))
                images, error = kubiko.resolve_visual_images(
                    phrase,
                    capture_fn=lambda: (_ for _ in ()).throw(
                        AssertionError("capture interdite")))
                self.assertEqual((images, error), ([], None))

    def test_debug_log_shows_transcription_route_and_capture(self):
        route = kubiko.choose_route(
            "Prends une photo", config=kubiko.resolve_config({}),
            has_camera_image=True)
        line = kubiko.debug_route_log(
            "Prends une photo", route, captured=True, image_count=1)
        self.assertIn("Prends une photo", line)
        self.assertIn("route vision", line)
        self.assertIn("capture webcam", line)
