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
