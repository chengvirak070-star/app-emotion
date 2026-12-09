"""Emotion Detector with Mood Log — Streamlit app.

Run with:  streamlit run app.py
"""
from __future__ import annotations

import json
import sys
import time

import cv2
import streamlit as st

import charts
import config
import database
from detector import draw_overlay

st.set_page_config(page_title="Emotion Detector · Mood Log", page_icon="🙂", layout="wide")


# --------------------------------------------------------------------------- cached resources
@st.cache_resource
def init_storage() -> bool:
    database.init_db()
    return True


@st.cache_resource(show_spinner="Loading emotion model…")
def get_detector():
    from detector import EmotionDetector

    return EmotionDetector()


@st.cache_resource
def get_camera():
    backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
    cap = cv2.VideoCapture(config.CAMERA_INDEX, backend)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
    return cap


def release_camera() -> None:
    try:
        get_camera().release()
    finally:
        get_camera.clear()


init_storage()
ss = st.session_state
ss.setdefault("session_id", None)
ss.setdefault("last_log", 0.0)
ss.setdefault("last_finished", None)
ss.setdefault("camera_on", False)


# --------------------------------------------------------------------------- session controls
def on_start() -> None:
    ss.session_id = database.start_session(ss.get("note_input", ""))
    ss.last_log = 0.0
    ss.camera_on = True
    if config.MODEL_PATH.exists():
        get_detector().reset()


def on_stop() -> None:
    if ss.session_id is not None:
        database.end_session(ss.session_id)
        ss.last_finished = ss.session_id
    ss.session_id = None


def on_camera_toggle() -> None:
    if not ss.camera_on:
        if ss.session_id is not None:
            on_stop()
        release_camera()


def prob_bars_html(probs) -> str:
    rows = []
    for label, p in zip(config.CLASSES, probs):
        pct = float(p) * 100
        rows.append(
            f"<div style='display:flex;align-items:center;gap:8px;margin:4px 0'>"
            f"<span style='width:80px'>{label}</span>"
            f"<div style='flex:1;background:rgba(128,128,128,.15);border-radius:4px;height:16px'>"
            f"<div style='width:{pct:.0f}%;background:{config.EMOTION_COLORS[label]};height:16px;border-radius:4px'></div></div>"
            f"<span style='width:40px;text-align:right'>{pct:.0f}%</span></div>"
        )
    return "".join(rows)


def show_session_report(session_id: int) -> None:
    entries = database.load_entries(session_id)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Time in each emotion**")
        kind = st.radio("Chart", ["Pie", "Bar"], horizontal=True, key=f"kind_{session_id}",
                        label_visibility="collapsed")
        fig = charts.session_summary_pie(entries) if kind == "Pie" else charts.session_summary_bar(entries)
        st.plotly_chart(fig, width="stretch", key=f"sum_{session_id}")
    with c2:
        st.markdown("**Mood timeline**")
        st.plotly_chart(charts.mood_timeline(entries), width="stretch", key=f"tl_{session_id}")
    st.download_button(
        "⬇ Download this session as CSV", entries.to_csv(index=False).encode(),
        file_name=f"mood_session_{session_id}.csv", mime="text/csv", key=f"dl_{session_id}",
    )


# --------------------------------------------------------------------------- pages
def page_live() -> None:
    st.title("🎥 Live emotion detector")

    if not config.MODEL_PATH.exists():
        st.error(
            f"Model not found at `{config.MODEL_PATH.relative_to(config.BASE_DIR)}`.\n\n"
            "Train it with `notebooks/train_model.ipynb` in Google Colab, download "
            "`emotion_model.keras` and put it in the `models/` folder, then reload this page."
        )
        st.stop()

    running = ss.session_id is not None
    ctl1, ctl2, ctl3 = st.columns([3, 1.2, 1])
    with ctl1:
        st.text_input("Session note (optional)", key="note_input", placeholder="e.g. studying OS",
                      disabled=running)
    with ctl2:
        st.write("")
        if running:
            st.button("■ Stop session", on_click=on_stop, type="primary", width="stretch")
        else:
            st.button("▶ Start session", on_click=on_start, type="primary", width="stretch")
    with ctl3:
        st.write("")
        st.toggle("Camera on", key="camera_on", on_change=on_camera_toggle)

    if not running and ss.last_finished is not None:
        with st.expander(f"Summary of session #{ss.last_finished}", expanded=True):
            show_session_report(ss.last_finished)

    if not ss.camera_on:
        st.info("Turn the camera on to preview, or press **Start session** to start logging.")
        return

    video_col, side_col = st.columns([3, 2])
    frame_ph = video_col.empty()
    status_ph = side_col.empty()
    bars_ph = side_col.empty()
    log_ph = side_col.empty()

    detector = get_detector()
    cap = get_camera()
    if not cap.isOpened():
        st.error("Could not open the webcam. Close other apps using it and try again.")
        release_camera()
        return

    st.caption(f"Face detection: **{detector.faces.backend}** · frames are processed in memory and never saved.")
    frame_times: list[float] = []
    last_side_update = 0.0
    fails = 0
    entries_logged = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            fails += 1
            if fails > 30:
                st.error("Lost the webcam feed.")
                release_camera()
                break
            continue
        fails = 0
        frame = cv2.flip(frame, 1)  # mirror view
        now = time.time()
        frame_times = [t for t in frame_times if now - t < 1.0] + [now]
        fps = len(frame_times)

        pred = detector.process(frame)
        # Encode to JPEG ourselves: much cheaper to send to the browser than raw pixels / PNG.
        ok_jpg, jpg = cv2.imencode(".jpg", draw_overlay(frame, pred, fps), [cv2.IMWRITE_JPEG_QUALITY, 75])
        if ok_jpg:
            frame_ph.image(jpg.tobytes(), width="stretch")

        # FR7: one log entry every 2 seconds while a session runs (only when a face is visible)
        if ss.session_id is not None and pred.has_face and now - ss.last_log >= config.LOG_INTERVAL_SECONDS:
            database.add_entry(ss.session_id, pred.label, pred.confidence)
            ss.last_log = now
            entries_logged += 1

        if now - last_side_update > 0.3:
            last_side_update = now
            if pred.has_face:
                color = config.EMOTION_COLORS[pred.label]
                status_ph.markdown(
                    f"<div style='font-size:2.2rem;font-weight:700;color:{color}'>{pred.label}</div>"
                    f"<div style='opacity:.7'>confidence {pred.confidence * 100:.0f}% · smoothed over "
                    f"{len(detector.history)} frames · {fps} FPS</div>",
                    unsafe_allow_html=True,
                )
                bars_ph.markdown(prob_bars_html(pred.probs), unsafe_allow_html=True)
            else:
                status_ph.markdown("<div style='font-size:1.6rem;color:#d9534f'>No face detected</div>",
                                   unsafe_allow_html=True)
                bars_ph.empty()
            if ss.session_id is not None:
                log_ph.success(f"● Recording session #{ss.session_id} — {entries_logged} entries this view")
            else:
                log_ph.caption("Preview only — not logging.")


def page_sessions() -> None:
    st.title("📒 Mood log")
    sessions = database.load_sessions()
    if sessions.empty:
        st.info("No sessions yet. Start one on the **Live** page.")
        return

    all_entries = database.load_entries()
    st.download_button("⬇ Export full mood log (CSV)", all_entries.to_csv(index=False).encode(),
                       file_name="mood_log.csv", mime="text/csv")

    view = sessions.copy()
    view["duration_min"] = ((view["ended_at"] - view["started_at"]).dt.total_seconds() / 60).round(1)
    st.dataframe(view[["id", "started_at", "ended_at", "duration_min", "note", "dominant_emotion", "entries"]],
                 hide_index=True, width="stretch")

    def label(sid: int) -> str:
        r = sessions.set_index("id").loc[sid]
        note = f" — {r['note']}" if r["note"] else ""
        return f"#{sid} · {r['started_at']:%Y-%m-%d %H:%M}{note}"

    sid = st.selectbox("Session", sessions["id"].tolist(), format_func=label)
    row = sessions.set_index("id").loc[sid]
    is_live = sid == ss.session_id

    c1, c2 = st.columns([4, 1])
    with c1:
        new_note = st.text_input("Note", value=row["note"] or "", key=f"note_{sid}")
        if new_note != (row["note"] or ""):
            database.update_note(sid, new_note)
            st.toast("Note saved")
    with c2:
        st.write("")
        if st.button("🗑 Delete session", disabled=is_live, key=f"del_{sid}"):
            database.delete_session(sid)
            st.rerun()

    show_session_report(sid)


def page_daily() -> None:
    st.title("📅 Daily mood history")
    fig, table = charts.daily_history(database.load_entries())
    st.plotly_chart(fig, width="stretch")
    if not table.empty:
        st.dataframe(table, hide_index=True, width="stretch")


def page_model() -> None:
    st.title("🧠 Model")
    metrics_path = config.MODEL_PATH.parent / "metrics.json"
    st.write(f"Model file: `{config.MODEL_PATH.name}` — "
             f"{'found ✅' if config.MODEL_PATH.exists() else 'missing ❌'}")
    st.write("Classes (output order): " + ", ".join(config.CLASSES))
    if metrics_path.exists():
        m = json.loads(metrics_path.read_text())
        c = st.columns(3)
        c[0].metric("Test accuracy (own CNN)", f"{m['test_accuracy'] * 100:.1f}%")
        if m.get("deepface_accuracy") is not None:
            c[1].metric("DeepFace baseline", f"{m['deepface_accuracy'] * 100:.1f}%",
                        help=f"on {m.get('deepface_n', '?')} test images")
            c[2].metric("Own CNN, same images", f"{m['own_on_deepface_subset'] * 100:.1f}%")
        if "report" in m:
            import pandas as pd

            st.markdown("**Precision / recall per class**")
            rep = pd.DataFrame(m["report"]).T.round(3)
            st.dataframe(rep, width="stretch")
        cm_png = config.MODEL_PATH.parent / "confusion_matrix.png"
        if cm_png.exists():
            st.image(str(cm_png), caption="Confusion matrix (test set)", width=520)
    else:
        st.info("Download `metrics.json` and `confusion_matrix.png` from the Colab notebook into "
                "`models/` to see the results here.")
    st.markdown("---")
    st.caption("This app detects facial **expressions**, not true inner feelings. A smile can be polite, "
               "a neutral face can hide stress. Accuracy drops with poor lighting, glare, side-facing heads "
               "and hands covering the face.")


PAGES = {"🎥 Live": page_live, "📒 Mood log": page_sessions, "📅 Daily history": page_daily, "🧠 Model": page_model}
with st.sidebar:
    st.header("Emotion Detector")
    choice = st.radio("Page", list(PAGES), label_visibility="collapsed")
    if ss.session_id is not None:
        st.success(f"Session #{ss.session_id} recording")
        if choice != "🎥 Live":
            st.caption("Logging pauses while you are off the Live page.")
    st.caption("🔒 No images or video are saved — only emotion labels and times, in `data/mood.db`.")

if choice != "🎥 Live" and ss.camera_on and ss.session_id is None:
    # leaving the live page without a session: free the webcam
    ss.camera_on = False
    release_camera()

PAGES[choice]()
