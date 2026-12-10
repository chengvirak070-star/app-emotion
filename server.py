"""FastAPI backend for the React UI.

Run:  uvicorn server:app --port 8000
The browser reads the webcam and posts JPEG frames to /api/predict. Frames are decoded in
memory, classified and discarded (NFR4); only labels, confidences and times go to data/mood.db.
"""
from __future__ import annotations

import os

os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")  # see detector.py: ~100x faster single-image calls
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import json
import threading
import time

import cv2
import numpy as np
import pandas as pd
from fastapi import Body, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

import config
import database
import telegram_auth

app = FastAPI(title="Emotion Detector API")
database.init_db()


# On a public server (the Dockerfile sets REQUIRE_TELEGRAM_AUTH=1) the API must never be open to
# everyone: without a bot token it refuses every /api call, and "local" requests get no free pass.
REQUIRE_AUTH = os.environ.get("REQUIRE_TELEGRAM_AUTH", "").strip().lower() in {"1", "true", "yes"}
DEPLOY_READY = telegram_auth.ENABLED and bool(telegram_auth.ALLOWED_IDS)
if REQUIRE_AUTH and not DEPLOY_READY:
    print("WARNING: REQUIRE_TELEGRAM_AUTH is on but TELEGRAM_BOT_TOKEN / ALLOWED_TELEGRAM_IDS are not set; "
          "all /api requests will be refused.", flush=True)


@app.get("/healthz")
def healthz():
    """Unauthenticated liveness check for hosting platforms (reveals nothing)."""
    return {"ok": True}


@app.middleware("http")
async def telegram_guard(request: Request, call_next):
    """In Telegram mode, /api is only for your own Telegram account (or this computer directly)."""
    if REQUIRE_AUTH and not DEPLOY_READY and request.url.path.startswith("/api"):
        return JSONResponse({"detail": "Server not configured: set TELEGRAM_BOT_TOKEN and ALLOWED_TELEGRAM_IDS."},
                            status_code=503)
    if telegram_auth.ENABLED and request.url.path.startswith("/api"):
        local = not REQUIRE_AUTH and telegram_auth.is_local_request(
            request.client.host if request.client else None, request.headers)
        init_data = request.headers.get("x-telegram-init-data") or request.query_params.get("tg", "")
        if not local and telegram_auth.verify_init_data(init_data) is None:
            return JSONResponse({"detail": "Open this app from your Telegram bot."}, status_code=401)
    return await call_next(request)

_lock = threading.Lock()
_detector = None
_last_log: dict[int, float] = {}
WEB_DIST = config.BASE_DIR / "web" / "dist"
METRICS = config.MODEL_PATH.parent / "metrics.json"
CM_PNG = config.MODEL_PATH.parent / "confusion_matrix.png"


def get_detector():
    global _detector
    if _detector is None:
        if not config.model_available():
            raise HTTPException(503, "Model not found: put emotion_model.keras (or .tflite) in the models/ folder.")
        from detector import EmotionDetector

        _detector = EmotionDetector()
    return _detector


def records(df: pd.DataFrame) -> list[dict]:
    return json.loads(df.to_json(orient="records", date_format="iso"))


# --------------------------------------------------------------------------- status + live
@app.get("/api/status")
def status():
    return {
        "model_found": config.model_available(),
        "classes": config.CLASSES,
        "colors": config.EMOTION_COLORS,
        "log_interval": config.LOG_INTERVAL_SECONDS,
        "smoothing_window": config.SMOOTHING_WINDOW,
        "face_backend": _detector.faces.backend if _detector else None,
        "model_backend": _detector.backend if _detector else None,
        "telegram_mode": telegram_auth.ENABLED,
    }


@app.post("/api/predict")
def predict(frame: UploadFile = File(...), session_id: int | None = Query(None), reset: bool = False):
    img = cv2.imdecode(np.frombuffer(frame.file.read(), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Could not decode the frame.")
    with _lock:
        det = get_detector()
        if reset:
            det.reset()
        pred = det.process(img)
        window = len(det.history)
    del img  # nothing is kept

    logged = False
    if session_id is not None and pred.has_face:
        now = time.time()
        if now - _last_log.get(session_id, 0.0) >= config.LOG_INTERVAL_SECONDS:  # FR7
            database.add_entry(session_id, pred.label, pred.confidence)
            _last_log[session_id] = now
            logged = True

    return {
        "face": pred.has_face,
        "box": list(pred.box) if pred.box else None,
        "label": pred.label,
        "confidence": pred.confidence,
        "probs": dict(zip(config.CLASSES, map(float, pred.probs))) if pred.probs is not None else None,
        "window": window,
        "logged": logged,
        "face_backend": det.faces.backend,
    }


# --------------------------------------------------------------------------- sessions
@app.get("/api/sessions")
def list_sessions():
    df = database.load_sessions()
    if df.empty:
        return []
    df["duration_min"] = ((df["ended_at"] - df["started_at"]).dt.total_seconds() / 60).round(1)
    return records(df)


@app.post("/api/sessions")
def start_session(payload: dict = Body(default={})):
    sid = database.start_session(payload.get("note", "") or "")
    _last_log.pop(sid, None)
    with _lock:
        if _detector is not None:
            _detector.reset()
    return {"id": sid}


@app.post("/api/sessions/{sid}/stop")
def stop_session(sid: int):
    database.end_session(sid)
    _last_log.pop(sid, None)
    return {"id": sid, "dominant_emotion": database.dominant_emotion(sid)}


@app.patch("/api/sessions/{sid}")
def update_session(sid: int, payload: dict = Body(...)):
    database.update_note(sid, payload.get("note", "") or "")
    return {"ok": True}


@app.delete("/api/sessions/{sid}")
def delete_session(sid: int):
    database.delete_session(sid)
    return {"ok": True}


@app.get("/api/sessions/{sid}/entries")
def session_entries(sid: int):
    df = database.load_entries(sid)
    counts = df["emotion"].value_counts().reindex(config.CLASSES, fill_value=0)
    total = int(counts.sum())
    share = [{"emotion": e, "entries": int(c), "percent": round(c / total * 100, 1) if total else 0.0}
             for e, c in counts.items()]
    return {"entries": records(df), "share": share}


@app.get("/api/export.csv")
def export_csv(session_id: int | None = None):
    df = database.load_entries(session_id)
    name = f"mood_session_{session_id}.csv" if session_id else "mood_log.csv"
    return Response(df.to_csv(index=False), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


# --------------------------------------------------------------------------- daily + model
@app.get("/api/daily")
def daily():
    df = database.load_entries()
    if df.empty:
        return []
    df["day"] = df["time"].dt.strftime("%Y-%m-%d")
    counts = df.groupby(["day", "emotion"]).size().unstack(fill_value=0).reindex(columns=config.CLASSES, fill_value=0)
    out = []
    for day, row in counts.sort_index().iterrows():
        total = int(row.sum())
        out.append({
            "day": day,
            "percent": {e: round(row[e] / total * 100, 1) for e in config.CLASSES},
            "dominant": row.idxmax(),
            "minutes": round(total * config.LOG_INTERVAL_SECONDS / 60, 1),
        })
    return out


@app.get("/api/model")
def model_info():
    metrics = json.loads(METRICS.read_text()) if METRICS.exists() else None
    return {"model_found": config.model_available(), "classes": config.CLASSES,
            "metrics": metrics, "has_confusion_matrix": CM_PNG.exists()}


@app.get("/api/model/confusion_matrix.png")
def confusion_matrix():
    if not CM_PNG.exists():
        raise HTTPException(404)
    return FileResponse(CM_PNG)


# --------------------------------------------------------------------------- React build
if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
