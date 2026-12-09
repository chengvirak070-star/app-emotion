import { useEffect, useRef, useState } from "react";
import { api, CLASSES, COLORS } from "./api.js";
import SessionReport from "./SessionReport.jsx";
import { EmotionIcon, IconCamera, IconLock, IconVideoOff } from "./icons.jsx";
import { haptic, inTelegram } from "./telegram.js";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const clock = (ms) => {
  const s = Math.floor(ms / 1000);
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
};

// FR12: all 5 probabilities as live bars
function ProbBars({ probs, top }) {
  return (
    <div className="probs">
      {CLASSES.map((c) => {
        const p = probs ? probs[c] * 100 : 0;
        return (
          <div className={c === top ? "prob top" : "prob"} key={c}>
            <span className="prob-emoji"><EmotionIcon emotion={c} size={20} /></span>
            <span className="prob-name">{c}</span>
            <div className="prob-track">
              <div className="prob-fill" style={{ width: `${p}%`, background: COLORS[c] }} />
            </div>
            <span className="prob-val">{p.toFixed(0)}%</span>
          </div>
        );
      })}
    </div>
  );
}

export default function LivePage({ onSessionChange }) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const runningRef = useRef(false);
  const sessionRef = useRef(null);
  const resetRef = useRef(false);

  const [status, setStatus] = useState(null);
  const [cameraOn, setCameraOn] = useState(false);
  const [session, setSession] = useState(null);
  const [startedAt, setStartedAt] = useState(null);
  const [elapsed, setElapsed] = useState(0);
  const [note, setNote] = useState("");
  const [pred, setPred] = useState(null);
  const [size, setSize] = useState({ w: 640, h: 480 });
  const [fps, setFps] = useState(0);
  const [logged, setLogged] = useState(0);
  const [error, setError] = useState(null);
  const [summaryId, setSummaryId] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.status().then(setStatus).catch(() => setError("Can't reach the backend. Is server.py running?"));
    return () => stopCamera();
  }, []);

  useEffect(() => {
    if (!startedAt) return;
    setElapsed(Date.now() - startedAt);
    const t = setInterval(() => setElapsed(Date.now() - startedAt), 1000);
    return () => clearInterval(t);
  }, [startedAt]);

  // Capture -> send -> show, one frame at a time (the next frame is sent when the answer arrives).
  async function loop() {
    if (!canvasRef.current) canvasRef.current = document.createElement("canvas");
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    const times = [];
    while (runningRef.current) {
      const v = videoRef.current;
      if (!v || v.readyState < 2 || !v.videoWidth) {
        await sleep(50);
        continue;
      }
      canvas.width = v.videoWidth;
      canvas.height = v.videoHeight;
      ctx.drawImage(v, 0, 0);
      const blob = await new Promise((r) => canvas.toBlob(r, "image/jpeg", 0.7));
      try {
        const reset = resetRef.current;
        resetRef.current = false;
        const p = await api.predict(blob, sessionRef.current, reset);
        if (!runningRef.current) break;
        setPred(p);
        setSize({ w: canvas.width, h: canvas.height });
        if (p.logged) setLogged((n) => n + 1);
        const now = performance.now();
        times.push(now);
        while (times[0] < now - 1000) times.shift();
        setFps(times.length);
        setError(null);
      } catch (e) {
        setError(e.message);
        await sleep(1000);
      }
    }
  }

  async function startCamera() {
    if (runningRef.current) return true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;
      videoRef.current.srcObject = stream;
      await videoRef.current.play();
      runningRef.current = true;
      setCameraOn(true);
      loop();
      return true;
    } catch (e) {
      setError(
        `Couldn't open the camera (${e.message}).` +
          (inTelegram ? " Allow camera access for Telegram in your device settings, then reopen the app." : "")
      );
      return false;
    }
  }

  function stopCamera() {
    runningRef.current = false;
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setCameraOn(false);
    setPred(null);
    setFps(0);
  }

  async function startSession() {
    setBusy(true);
    try {
      if (!(await startCamera())) return;
      const { id } = await api.startSession(note);
      sessionRef.current = id;
      resetRef.current = true;
      setSession(id);
      setStartedAt(Date.now());
      setLogged(0);
      setSummaryId(null);
      onSessionChange?.(id);
      haptic("success");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function stopSession() {
    const id = sessionRef.current;
    sessionRef.current = null;
    setSession(null);
    setStartedAt(null);
    setNote("");
    onSessionChange?.(null);
    haptic("medium");
    try {
      await api.stopSession(id);
      setSummaryId(id);
    } catch (e) {
      setError(e.message);
    }
  }

  function toggleCamera() {
    if (cameraOn) {
      if (session != null) stopSession();
      stopCamera();
    } else startCamera();
  }

  // Face box in % of the frame. The video is shown mirrored, so flip x.
  const box =
    pred?.face && pred.box
      ? {
          left: `${((size.w - pred.box[0] - pred.box[2]) / size.w) * 100}%`,
          top: `${(pred.box[1] / size.h) * 100}%`,
          width: `${(pred.box[2] / size.w) * 100}%`,
          height: `${(pred.box[3] / size.h) * 100}%`,
        }
      : null;
  const face = Boolean(pred?.face);
  const accent = face ? COLORS[pred.label] : "var(--muted)";
  const recording = session != null;

  if (status && !status.model_found) {
    return (
      <div className="page">
        <h1 className="title">Live</h1>
        <div className="notice error">
          Model not found. Train it with <code>notebooks/train_model.ipynb</code> and put{" "}
          <code>emotion_model.keras</code> in <code>models/</code>, then restart the server.
        </div>
      </div>
    );
  }

  return (
    <div className="page">
      <header className="head">
        <div>
          <h1 className="title">Live</h1>
          <p className="subtitle">{recording ? "Recording your mood" : "See your expression in real time"}</p>
        </div>
      </header>

      {error && <div className="notice error">{error}</div>}

      <div className={`camera ${recording ? "rec" : ""}`}>
        <video ref={videoRef} muted playsInline className="video" />

        {!cameraOn && (
          <div className="camera-off">
            <div className="camera-off-icon">
              <IconCamera size={30} />
            </div>
            <p>Camera is off</p>
            <button className="pill light" onClick={startCamera}>
              Turn on camera
            </button>
          </div>
        )}

        {box && (
          <div className="facebox" style={{ ...box, borderColor: accent }}>
            <span className="facetag" style={{ background: accent }}>
              <EmotionIcon emotion={pred.label} color="#fff" size={16} /> {(pred.confidence * 100).toFixed(0)}%
            </span>
          </div>
        )}

        {cameraOn && (
          <div className="cam-top">
            {recording ? (
              <span className="chip rec">
                <span className="dot" /> REC {clock(elapsed)}
              </span>
            ) : (
              <span className="chip">Preview</span>
            )}
            <span className="chip">{fps} FPS</span>
          </div>
        )}
        {cameraOn && pred && !face && <div className="noface">No face detected</div>}
        {cameraOn && (
          <button className="cam-toggle" onClick={toggleCamera} aria-label="Turn camera off">
            <IconVideoOff size={20} />
          </button>
        )}
      </div>

      <section className="mood" style={{ "--accent": accent }}>
        <div className="mood-emoji">
          <EmotionIcon emotion={face ? pred.label : cameraOn ? "None" : "Idle"} size={38}
            color={face ? undefined : "var(--muted)"} />
        </div>
        <div className="mood-text">
          <div className="mood-label">{face ? pred.label : cameraOn ? "No face" : "Waiting"}</div>
          <div className="mood-sub">
            {face
              ? `${(pred.confidence * 100).toFixed(0)}% confident · smoothed over ${pred.window} frames`
              : cameraOn
                ? "Look at the camera with light on your face"
                : "Turn on the camera to start"}
          </div>
        </div>
        {face && (
          <div className="ring" style={{ "--p": pred.confidence * 100 }}>
            <span>{(pred.confidence * 100).toFixed(0)}</span>
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-title">All emotions</div>
        <ProbBars probs={face ? pred.probs : null} top={face ? pred.label : null} />
      </section>

      <section className="session-box">
        {recording ? (
          <>
            <div className="session-stats">
              <div>
                <div className="stat-num">{clock(elapsed)}</div>
                <div className="stat-cap">duration</div>
              </div>
              <div>
                <div className="stat-num">{logged}</div>
                <div className="stat-cap">entries saved</div>
              </div>
              <div>
                <div className="stat-num">#{session}</div>
                <div className="stat-cap">session</div>
              </div>
            </div>
            <button className="cta stop" onClick={stopSession}>
              <span className="square" /> Stop session
            </button>
          </>
        ) : (
          <>
            <input
              className="field"
              placeholder="What are you doing? (optional, e.g. studying OS)"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            <button className="cta" onClick={startSession} disabled={busy}>
              <span className="dot white" /> {busy ? "Starting…" : "Start session"}
            </button>
          </>
        )}
        <p className="fine">
          <IconLock size={13} /> Frames stay in memory and are never saved. One entry is logged every{" "}
          {status?.log_interval ?? 2} s while your face is visible.
        </p>
      </section>

      {summaryId != null && (
        <section className="summary">
          <div className="section-head">
            <h2>Session #{summaryId} summary</h2>
            <button className="link" onClick={() => setSummaryId(null)}>
              Hide
            </button>
          </div>
          <SessionReport sessionId={summaryId} />
        </section>
      )}
    </div>
  );
}
