"""Convert models/emotion_model.keras to models/emotion_model.tflite (float32, no quantisation).

The server runs the .tflite file with LiteRT, which needs far less memory than full TensorFlow.
Re-run this after retraining:  python convert_to_tflite.py
"""
import os

os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import tensorflow as tf

import config

model = tf.keras.models.load_model(config.MODEL_PATH, compile=False)
converter = tf.lite.TFLiteConverter.from_keras_model(model)
tflite_bytes = converter.convert()  # float32 on purpose: keeps the exact accuracy of the Keras model
config.TFLITE_PATH.write_bytes(tflite_bytes)
print(f"Wrote {config.TFLITE_PATH} ({len(tflite_bytes) / 2**20:.1f} MB)")
