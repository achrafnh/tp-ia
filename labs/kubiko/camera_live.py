"""Aperçu OpenCV et images temporaires associées à une prise de parole."""
import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Condition, Event, Thread

FRAME_TIMEOUT = 1.0
WINDOW = "Kubiko - Webcam"


class CameraClosed(Exception):
    pass


class LiveCamera:
    def __init__(self):
        self.closed = False
        self._changed = Condition()
        self._latest_at = time.monotonic()
        self._recording = None
        self._audio_process = None

    @contextmanager
    def record_images(self):
        with self._changed:
            if self.closed:
                raise CameraClosed
            frames = []
            self._recording = frames
        try:
            yield frames
        finally:
            with self._changed:
                self._recording = None

    def update(self, cv2, frame, captured_at):
        with self._changed:
            if self._recording is not None:
                ok, jpeg = cv2.imencode(".jpg", frame)
                if ok:
                    self._recording.append((captured_at, jpeg.tobytes()))
            self._latest_at = captured_at
            self._changed.notify_all()

    def images_at(self, frames, speech_end, count):
        with self._changed:
            if self.closed:
                return []
        images = [jpeg for captured_at, jpeg in frames if 0 <= speech_end - captured_at < FRAME_TIMEOUT]
        return images[-count:] if len(images) >= count else []

    def confirm_stream(self):
        # Exiger une nouvelle image après la transcription avant d'envoyer le JPEG retenu.
        with self._changed:
            checked_at = time.monotonic()
            changed = self._changed.wait_for(
                lambda: self.closed or self._latest_at >= checked_at, timeout=FRAME_TIMEOUT
            )
            return changed and not self.closed

    def start_audio(self, command):
        """Démarre un processus audio en flux (arecord PCM) suivi par close()."""
        with self._changed:
            if self.closed:
                raise CameraClosed
            process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            )
            self._audio_process = process
            return process

    def run_audio(self, command, *, input=None, encoding=None, stdin=None, timeout=None, check=False,
                  stderr=None, env=None):
        with self._changed:
            if self.closed:
                raise CameraClosed
            process = subprocess.Popen(
                command, stdin=subprocess.PIPE if input is not None else stdin, encoding=encoding,
                stderr=stderr, env=env,
            )
            self._audio_process = process
        try:
            with process:
                try:
                    process.communicate(input, timeout=timeout)
                except subprocess.TimeoutExpired:
                    process.kill()
                    raise
            if self.closed:
                raise CameraClosed
            if check and process.returncode:
                raise subprocess.CalledProcessError(process.returncode, command)
        finally:
            with self._changed:
                self._audio_process = None

    def close(self):
        with self._changed:
            self.closed = True
            process = self._audio_process
            self._changed.notify_all()
        if process is not None:
            process.kill()
            process.wait()


def run_preview(conversation):
    try:
        import cv2
    except ImportError as error:
        raise RuntimeError("OpenCV est indisponible. Voir l’installation dans le README.") from error
    display = os.environ.get("DISPLAY")
    if not (display or os.environ.get("WAYLAND_DISPLAY")):
        raise RuntimeError("L’aperçu webcam nécessite une session graphique.")
    qt_platforms = Path(cv2.__file__).parent / "qt" / "plugins" / "platforms"
    if display and (qt_platforms / "libqxcb.so").is_file() and not any(qt_platforms.glob("libqwayland*.so")):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

    camera = LiveCamera()
    finished = Event()
    status = 1

    def talk():
        nonlocal status
        try:
            status = conversation(camera)
        except CameraClosed:
            status = 0
        finally:
            finished.set()

    device = cv2.VideoCapture(0, cv2.CAP_V4L2)
    try:
        if not device.isOpened():
            raise RuntimeError("Impossible d’ouvrir la webcam /dev/video0.")
        device.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        device.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        device.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        # Récupérer la première trame remet le tampon en file avant waitAny.
        ok, frame = device.read()
        if not ok or frame is None:
            raise RuntimeError("La webcam est ouverte, mais aucune première image n’a été reçue.")
        last_frame = time.monotonic()
        camera.update(cv2, frame, last_frame)
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        cv2.imshow(WINDOW, frame)
        Thread(target=talk, daemon=True).start()
        while not finished.is_set():
            if cv2.waitKey(1) & 0xFF == 27 or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                return 0
            ready, _ = cv2.VideoCapture.waitAny([device], 100_000_000)
            if not ready:
                if time.monotonic() - last_frame >= FRAME_TIMEOUT:
                    raise RuntimeError("La webcam ne fournit plus d’image.")
                continue
            ok, frame = device.retrieve()
            if not ok or frame is None:
                raise RuntimeError("Le flux de la webcam s’est arrêté.")
            last_frame = time.monotonic()
            camera.update(cv2, frame, last_frame)
            cv2.imshow(WINDOW, frame)
        return status
    except cv2.error as error:
        raise RuntimeError(f"Aperçu webcam interrompu. {error}") from error
    finally:
        try:
            camera.close()
        finally:
            device.release()
            cv2.destroyAllWindows()
