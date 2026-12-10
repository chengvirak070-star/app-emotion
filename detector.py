"""Face detection + emotion prediction + smoothing.

Pipeline per frame:
  1. find the face (MediaPipe; OpenCV Haar cascade as an offline fallback)
  2. crop -> grayscale -> 48x48 -> scale to 0-1   (same as training)
  3. classify with the trained CNN (5 probabilities)
  4. average the last N predictions so the label does not flicker

Frames are processed in memory only; nothing is written to disk (NFR4).
"""
from __future__ import annotations

import os

# oneDNN makes single-image CNN calls ~100x slower on this CPU (380 ms vs 3 ms). Must be set before TF loads.
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

from collections import deque
from dataclasses import dataclass

import cv2
import numpy as np

import config


@dataclass
class Prediction:
    box: tuple[int, int, int, int] | None      # x, y, w, h in frame pixels
    probs: np.ndarray | None                    # smoothed probabilities, len == len(CLASSES)
    label: str | None
    confidence: float

    @property
    def has_face(self) -> bool:
        return self.box is not None


# --------------------------------------------------------------------------- face detection
class FaceFinder:
    """Returns the largest face box in a BGR frame, or None."""

    def __init__(self, min_confidence: float = config.MIN_DETECTION_CONFIDENCE):
        self.backend = "haar"
        self._mp = None
        # FACE_DETECTOR=haar skips MediaPipe entirely (it also imports TensorFlow, ~400 MB, when installed).
        skip_mp = os.environ.get("FACE_DETECTOR", "").strip().lower() == "haar"
        try:
            if skip_mp:
                raise ImportError("FACE_DETECTOR=haar")
            import mediapipe as mp  # noqa: WPS433

            solutions = getattr(mp, "solutions", None)
            if solutions is not None and hasattr(solutions, "face_detection"):
                self._mp = solutions.face_detection.FaceDetection(
                    model_selection=0, min_detection_confidence=min_confidence
                )
                self.backend = "mediapipe"
        except Exception:  # mediapipe missing or the legacy API was removed
            self._mp = None
        if self._mp is None:
            path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            self._haar = cv2.CascadeClassifier(path)

    def find(self, frame_bgr: np.ndarray) -> tuple[int, int, int, int] | None:
        h, w = frame_bgr.shape[:2]
        boxes: list[tuple[int, int, int, int]] = []
        if self._mp is not None:
            result = self._mp.process(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
            for det in result.detections or []:
                bb = det.location_data.relative_bounding_box
                boxes.append((int(bb.xmin * w), int(bb.ymin * h), int(bb.width * w), int(bb.height * h)))
        else:
            gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
            found = self._haar.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
            boxes = [tuple(map(int, b)) for b in found]
        if not boxes:
            return None
        # Out of scope: multiple faces. Use the biggest one.
        return max(boxes, key=lambda b: b[2] * b[3])


# --------------------------------------------------------------------------- preprocessing
def preprocess_face(frame_bgr: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray | None:
    """Crop, grayscale, resize to 48x48, scale 0-1. Returns shape (1, 48, 48, 1)."""
    x, y, w, h = box
    mx, my = int(w * config.FACE_MARGIN), int(h * config.FACE_MARGIN)
    H, W = frame_bgr.shape[:2]
    x0, y0 = max(0, x - mx), max(0, y - my)
    x1, y1 = min(W, x + w + mx), min(H, y + h + my)
    if x1 - x0 < 10 or y1 - y0 < 10:
        return None
    face = cv2.cvtColor(frame_bgr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    face = cv2.resize(face, (config.IMG_SIZE, config.IMG_SIZE), interpolation=cv2.INTER_AREA)
    face = face.astype("float32") / 255.0
    return face.reshape(1, config.IMG_SIZE, config.IMG_SIZE, 1)


# --------------------------------------------------------------------------- detector
class _LiteModel:
    """Runs models/emotion_model.tflite with LiteRT: same outputs as Keras, a fraction of the memory."""

    def __init__(self, path):
        from ai_edge_litert.interpreter import Interpreter  # noqa: WPS433

        self.interp = Interpreter(model_path=str(path), num_threads=1)
        self.interp.allocate_tensors()
        self.inp = self.interp.get_input_details()[0]["index"]
        out = self.interp.get_output_details()[0]
        self.out = out["index"]
        self.n_out = int(out["shape"][-1])

    def predict(self, face: np.ndarray) -> np.ndarray:
        self.interp.set_tensor(self.inp, face.astype("float32", copy=False))
        self.interp.invoke()
        return self.interp.get_tensor(self.out)[0].copy()


class _KerasModel:
    def __init__(self, path):
        import tensorflow as tf  # imported here so the rest of the app loads fast

        self.model = tf.keras.models.load_model(path, compile=False)
        self.n_out = int(self.model.output_shape[-1])

    def predict(self, face: np.ndarray) -> np.ndarray:
        return np.asarray(self.model.predict_on_batch(face))[0]


def load_model(backend: str | None = None):
    """backend: "tflite", "keras" or None (env EMOTION_BACKEND, else LiteRT when the .tflite file exists)."""
    backend = (backend or os.environ.get("EMOTION_BACKEND", "")).strip().lower()
    if backend != "keras" and config.TFLITE_PATH.exists():
        try:
            return _LiteModel(config.TFLITE_PATH)
        except ImportError:
            if backend == "tflite":
                raise
    if backend == "tflite":
        raise FileNotFoundError(f"{config.TFLITE_PATH} not found: run convert_to_tflite.py")
    return _KerasModel(config.MODEL_PATH)


class EmotionDetector:
    def __init__(self, backend: str | None = None):
        self.model = load_model(backend)
        self.backend = "tflite" if isinstance(self.model, _LiteModel) else "keras"
        if self.model.n_out != len(config.CLASSES):
            raise ValueError(
                f"Model has {self.model.n_out} outputs but config.CLASSES has {len(config.CLASSES)} labels."
            )
        self.faces = FaceFinder()
        self.history: deque[np.ndarray] = deque(maxlen=config.SMOOTHING_WINDOW)
        # Warm-up call so the first real frame is not slow.
        self.model.predict(np.zeros((1, config.IMG_SIZE, config.IMG_SIZE, 1), "float32"))

    def reset(self) -> None:
        self.history.clear()

    def predict_raw(self, face: np.ndarray) -> np.ndarray:
        return self.model.predict(face)

    def process(self, frame_bgr: np.ndarray) -> Prediction:
        box = self.faces.find(frame_bgr)
        if box is None:
            self.history.clear()  # don't let an old face leak into the next one
            return Prediction(None, None, None, 0.0)
        face = preprocess_face(frame_bgr, box)
        if face is None:
            return Prediction(None, None, None, 0.0)
        self.history.append(self.predict_raw(face))
        probs = np.mean(self.history, axis=0)
        idx = int(np.argmax(probs))
        return Prediction(box, probs, config.CLASSES[idx], float(probs[idx]))


# --------------------------------------------------------------------------- drawing
def _hex_to_bgr(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return (b, g, r)


def draw_overlay(frame_bgr: np.ndarray, pred: Prediction, fps: float | None = None) -> np.ndarray:
    out = frame_bgr.copy()
    if pred.has_face:
        x, y, w, h = pred.box
        color = _hex_to_bgr(config.EMOTION_COLORS.get(pred.label, "#00ff00"))
        cv2.rectangle(out, (x, y), (x + w, y + h), color, 2)
        text = f"{pred.label} {pred.confidence * 100:.0f}%"
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
        ty = max(th + 10, y)
        cv2.rectangle(out, (x, ty - th - 10), (x + tw + 10, ty), color, -1)
        cv2.putText(out, text, (x + 5, ty - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    else:
        cv2.putText(out, "No face detected", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
    if fps is not None:
        pos = (out.shape[1] - 130, 30)
        cv2.putText(out, f"{fps:.1f} FPS", pos, cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
        cv2.putText(out, f"{fps:.1f} FPS", pos, cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return out
