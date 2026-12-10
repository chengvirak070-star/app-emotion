"""Shared settings for the Emotion Detector.

The class order below MUST match the order used in notebooks/train_model.ipynb.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "emotion_model.keras"
# Same model converted for LiteRT (convert_to_tflite.py). Used when present: much less memory than TensorFlow.
TFLITE_PATH = BASE_DIR / "models" / "emotion_model.tflite"
# DATA_DIR lets a server keep the mood log on a persistent disk (the Dockerfile uses /data).
DATA_DIR = Path(os.environ.get("DATA_DIR") or BASE_DIR / "data")
DB_PATH = DATA_DIR / "mood.db"


def model_available() -> bool:
    return MODEL_PATH.exists() or TFLITE_PATH.exists()

# Output order of the CNN (index -> label). Same order as the training notebook.
CLASSES = ["Angry", "Happy", "Sad", "Surprised", "Neutral"]

# One colour per emotion, used in every chart and on the video overlay.
EMOTION_COLORS = {
    "Angry": "#d9534f",
    "Happy": "#f0ad4e",
    "Sad": "#5b8def",
    "Surprised": "#9b59b6",
    "Neutral": "#8a8f98",
}

# Preprocessing (must match training): grayscale, 48x48, pixels scaled to 0-1.
IMG_SIZE = 48
FACE_MARGIN = 0.10           # extra border around the detected box (fraction of box size)

# Face detection
MIN_DETECTION_CONFIDENCE = 0.5

# Smoothing and logging
SMOOTHING_WINDOW = 10        # FR4: average the last 10 predictions
LOG_INTERVAL_SECONDS = 2.0   # FR7: one log entry every 2 seconds

# Camera
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

DATETIME_FMT = "%Y-%m-%d %H:%M:%S"
