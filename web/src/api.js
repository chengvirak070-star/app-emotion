// Small wrappers around the FastAPI backend (server.py).
import { initData } from "./telegram.js";

// Keep in sync with config.py (CLASSES order and EMOTION_COLORS).
export const CLASSES = ["Angry", "Happy", "Sad", "Surprised", "Neutral"];
export const COLORS = {
  Angry: "#d9534f",
  Happy: "#f0ad4e",
  Sad: "#5b8def",
  Surprised: "#9b59b6",
  Neutral: "#8a8f98",
};

export const EMOJI = { Angry: "😠", Happy: "😊", Sad: "😢", Surprised: "😮", Neutral: "😐" };

async function request(path, options = {}) {
  // In Telegram, send the signed login data so the backend knows it's you.
  const headers = { ...(options.headers || {}), ...(initData ? { "X-Telegram-Init-Data": initData } : {}) };
  const res = await fetch(path, { ...options, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail || detail;
    } catch {
      /* not JSON */
    }
    throw new Error(detail);
  }
  return res.json();
}

const json = (method, body) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body ?? {}),
});

export const api = {
  status: () => request("/api/status"),
  predict: (blob, sessionId, reset) => {
    const form = new FormData();
    form.append("frame", blob, "frame.jpg");
    const params = new URLSearchParams();
    if (sessionId != null) params.set("session_id", sessionId);
    if (reset) params.set("reset", "true");
    return request(`/api/predict?${params}`, { method: "POST", body: form });
  },
  sessions: () => request("/api/sessions"),
  startSession: (note) => request("/api/sessions", json("POST", { note })),
  stopSession: (id) => request(`/api/sessions/${id}/stop`, { method: "POST" }),
  updateNote: (id, note) => request(`/api/sessions/${id}`, json("PATCH", { note })),
  deleteSession: (id) => request(`/api/sessions/${id}`, { method: "DELETE" }),
  entries: (id) => request(`/api/sessions/${id}/entries`),
  daily: () => request("/api/daily"),
  model: () => request("/api/model"),
};

// Plain links (downloads, images) can't send headers, so the login data goes in the URL.
export const withAuth = (url) =>
  initData ? `${url}${url.includes("?") ? "&" : "?"}tg=${encodeURIComponent(initData)}` : url;

export const csvUrl = (sessionId) =>
  withAuth(sessionId != null ? `/api/export.csv?session_id=${sessionId}` : "/api/export.csv");

export const fmtTime = (iso) =>
  new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });

export const fmtDateTime = (iso) =>
  iso ? new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "—";
