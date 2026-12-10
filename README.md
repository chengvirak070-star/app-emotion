# Emotion Detector with Mood Log

Reads your face from the laptop webcam, detects your facial expression in real time
(**Happy, Sad, Surprised, Angry, Neutral**) with a CNN you train yourself on FER-2013,
and saves a mood log you can review as charts.

> The app detects facial **expressions**, not true inner feelings.

## Setup

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python test_webcam.py          # check the webcam (press Q to quit)
```

### Train the model (Google Colab)
1. Open `notebooks/train_model.ipynb` in Colab, set Runtime → **T4 GPU**, run all cells.
2. Download `emotion_model.keras` (plus `metrics.json` and `confusion_matrix.png`) into `models/`.

### Run — React UI (recommended)
```powershell
cd web; npm install; npm run build; cd ..      # first time only (and after changing web/src)
uvicorn server:app --port 8000
```
Open **http://localhost:8000** in Chrome or Edge and allow the camera.

The browser reads the webcam and sends frames to the Python backend (`server.py`), which
detects the face, runs the CNN and logs to `data/mood.db`. Frames are never saved.
The Live tab stays active while you look at other tabs, so logging continues.

To work on the UI with live reload, run the backend as above and, in a second terminal,
`cd web; npm run dev`, then open http://localhost:5173.

### Run as a Telegram Mini App
The same React app opens inside Telegram. Telegram needs an **https** address, so a free
Cloudflare tunnel forwards it to the server on your laptop (the laptop must stay on).

1. **Create the bot:** in Telegram, message **@BotFather** → `/newbot` → pick a name. Copy the token.
2. **Find your user id:** message **@userinfobot**; it replies with your numeric id.
3. **Lock the app to you:** copy `telegram.env.example` to `telegram.env` and fill in both values.
4. **Start the server:** `uvicorn server:app --port 8000`
5. **Start the tunnel** (install once with `winget install Cloudflare.cloudflared`):
   `cloudflared tunnel --url http://localhost:8000` → it prints an `https://….trycloudflare.com` address.
6. **Connect the bot:** @BotFather → `/mybots` → your bot → *Bot Settings* → *Menu Button* →
   send the https address, then a button title such as `Open`.
7. Open your bot in Telegram and tap the menu button. Allow camera access when asked.

The quick-tunnel address changes every time cloudflared restarts; repeat step 6 with the new one.

Security: with `telegram.env` set, every `/api` request through the tunnel must carry Telegram's
signed login data for an allowed account (checked in `telegram_auth.py`); anyone else gets 401.
Requests made directly on the laptop (http://localhost:8000) still work without Telegram.

Privacy: in Telegram mode, webcam frames travel over the internet (through Cloudflare) to your
laptop. They are still processed in memory and never saved, but the app is no longer offline-only.

### Run — Streamlit UI (alternative)
```powershell
streamlit run app.py
```
Don't run both at the same time; they would both try to use the webcam.

## Deploy to a server (Docker)
Instead of running on your laptop through a tunnel, you can host the Telegram Mini App on a server.
The `Dockerfile` builds the React UI and runs `server.py` without TensorFlow: the model runs as
`models/emotion_model.tflite` with LiteRT (`requirements-server.txt`). It gives the same predictions as
the `.keras` model (checked on 3,000 inputs: same top emotion every time, probabilities within 0.000001)
and the server needs ~260 MB RAM instead of ~570 MB. After retraining, run `python convert_to_tflite.py`.

```powershell
docker build -t emotion-detector .
docker run -p 8000:8000 -v mood-data:/data `
  -e TELEGRAM_BOT_TOKEN=<your bot token> -e ALLOWED_TELEGRAM_IDS=<your Telegram id> emotion-detector
```

**Render:** New → Blueprint → pick this repo; `render.yaml` sets up everything below and asks for the
two secrets.

On another hosting platform (Railway, Fly.io, a VPS…), deploy this repo as a **Docker** service and set:

| Setting | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | your bot token (set it as a secret in the host's dashboard, never commit it) |
| `ALLOWED_TELEGRAM_IDS` | your Telegram user id (comma-separate several) |
| Persistent disk / volume | mounted at `/data` (holds `mood.db`); without it the log is wiped on every redeploy |
| Memory | 512 MB is enough (the server uses ~260 MB); on Render that is the Starter plan |
| Health check path | `/healthz` |

The platform's `PORT` variable is respected. Then in BotFather set the Menu Button URL to the
service's `https://…` address (the camera only works over HTTPS).

Safety: the image sets `REQUIRE_TELEGRAM_AUTH=1`. Until both `TELEGRAM_BOT_TOKEN` and
`ALLOWED_TELEGRAM_IDS` are set, every `/api` call is refused (503), so your mood log is never
public by accident, and only your Telegram account can use it afterwards.

Privacy: when deployed, webcam frames are sent to the server for prediction. They are processed in
memory and never saved; only labels, confidences and times are stored in `/data/mood.db`.

## Pages
| Page | What it does | Requirements |
|---|---|---|
| Live | Webcam with face box, top emotion + confidence, 5 live probability bars, one-click Start/Stop session, optional note | FR1–FR7, FR12, FR13 |
| Mood log | All sessions, summary pie/bar, timeline, edit note, CSV export (one session or everything) | FR8–FR10, FR13 |
| Daily history | % per emotion per day + dominant mood per day | FR11 |
| Model | Test accuracy, precision/recall, confusion matrix, DeepFace comparison | NFR2, FR14 |

## How it works
1. **Capture** — OpenCV reads a frame.
2. **Find the face** — MediaPipe Face Detection (falls back to OpenCV's Haar cascade if the
   installed MediaPipe no longer ships the legacy `solutions` API — the case with MediaPipe 1.x).

TensorFlow's oneDNN option is turned off (`TF_ENABLE_ONEDNN_OPTS=0`) because it made
single-image predictions ~100× slower on the test laptop (380 ms → 3 ms per frame).
3. **Prepare** — crop (+10% margin), grayscale, 48×48, scale to 0–1 — identical to training.
4. **Classify** — CNN outputs 5 probabilities.
5. **Smooth and log** — average the last 10 predictions; while a session runs, save one entry every 2 s.

Settings (classes, smoothing window, log interval, camera index) are in `config.py`.
The class order in `config.CLASSES` must match the notebook.

## Mood log database
`data/mood.db` (SQLite, created automatically):
- `sessions(id, started_at, ended_at, note, dominant_emotion)`
- `mood_entries(id, session_id, time, emotion, confidence)`

Entries are only saved while a face is visible. Logging runs while the Live page is open.

## Privacy
Frames are processed in memory and discarded. No images or video are saved — only emotion
labels, confidences and timestamps, stored locally. Works offline after setup.

## Limitations
- A smile can be polite, not happy; a neutral face can hide stress.
- FER-2013 labels are noisy; 65–75% test accuracy is normal.
- Accuracy drops with poor or back lighting, glasses glare, side-facing heads, hands over the face.
- The dataset may not represent all ages and skin tones equally; results on your own face may differ.
- One face at a time (the largest is used).

## Project structure
```
server.py         FastAPI backend for the React UI (entry point)
telegram_auth.py  Locks the API to your Telegram account in Mini App mode
telegram.env      Your bot token + allowed user id (create from telegram.env.example; keep private)
web/              React UI (Vite + Recharts): Live, Mood log, Daily history, Model pages
app.py            Streamlit app (alternative UI)
detector.py       Face detection + emotion prediction + smoothing
database.py       SQLite save and load
charts.py         Mood charts (Plotly)
config.py         Classes, thresholds, log interval
test_webcam.py    Webcam check
notebooks/train_model.ipynb   Colab training notebook
models/emotion_model.keras    Trained model (73.6% test accuracy)
models/emotion_model.tflite   Same model for LiteRT (made by convert_to_tflite.py); used when present
data/mood.db                  Created automatically (not committed; DATA_DIR changes the folder)
Dockerfile                    Server image (React build + FastAPI + LiteRT, no TensorFlow)
requirements-server.txt       Slim server-only dependencies used by the Dockerfile
render.yaml                   Render Blueprint (Docker service + /data disk + secrets)
```
