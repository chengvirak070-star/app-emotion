import { useEffect, useState } from "react";
import { api, COLORS, csvUrl, fmtDateTime } from "./api.js";
import SessionReport from "./SessionReport.jsx";
import { EmotionIcon, IconBack, IconChevron, IconDownload, IconList, IconTrash } from "./icons.jsx";
import { haptic, openDownload } from "./telegram.js";

// window.confirm is blocked in some Telegram clients; use Telegram's own popup there.
const confirmAsync = (msg) =>
  new Promise((resolve) => {
    const tg = window.Telegram?.WebApp;
    if (tg?.initData && tg.showConfirm) tg.showConfirm(msg, (ok) => resolve(ok));
    else resolve(window.confirm(msg));
  });

function SessionCard({ s, live, onOpen }) {
  const dom = s.dominant_emotion;
  return (
    <button className="row-card" onClick={onOpen}>
      <span className="row-emoji" style={{ background: dom ? `${COLORS[dom]}22` : "var(--soft)" }}>
        {live ? (
          <span className="dot red" />
        ) : (
          <EmotionIcon emotion={dom || "None"} size={26} color={dom ? undefined : "var(--muted)"} />
        )}
      </span>
      <span className="row-main">
        <span className="row-title">{s.note || `Session #${s.id}`}</span>
        <span className="row-sub">
          {fmtDateTime(s.started_at)} · {live ? "recording" : s.ended_at ? `${s.duration_min} min` : "—"} ·{" "}
          {s.entries} entries
        </span>
      </span>
      {dom && !live && (
        <span className="tag" style={{ color: COLORS[dom], background: `${COLORS[dom]}1f` }}>
          {dom}
        </span>
      )}
      <IconChevron size={18} />
    </button>
  );
}

export default function MoodLogPage({ active, liveSession }) {
  const [sessions, setSessions] = useState(null);
  const [openId, setOpenId] = useState(null);
  const [note, setNote] = useState("");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState(null);

  const load = () =>
    api
      .sessions()
      .then((s) => {
        setSessions(s);
        setOpenId((cur) => (s.some((x) => x.id === cur) ? cur : null));
      })
      .catch((e) => setError(e.message));

  useEffect(() => {
    if (active) load();
  }, [active]);

  const current = sessions?.find((s) => s.id === openId);
  useEffect(() => {
    setNote(current?.note ?? "");
    setSaved(false);
  }, [openId, current?.note]);

  async function saveNote() {
    await api.updateNote(openId, note);
    setSaved(true);
    haptic("success");
    load();
  }

  async function remove() {
    if (!(await confirmAsync(`Delete session #${openId} and all its entries? This cannot be undone.`))) return;
    await api.deleteSession(openId);
    haptic("warning");
    setOpenId(null);
    load();
  }

  // ---------- detail view
  if (current) {
    const live = current.id === liveSession;
    return (
      <div className="page">
        <button className="back" onClick={() => setOpenId(null)}>
          <IconBack size={20} /> Mood log
        </button>
        <header className="head">
          <div>
            <h1 className="title">{current.note || `Session #${current.id}`}</h1>
            <p className="subtitle">
              {fmtDateTime(current.started_at)}
              {current.ended_at ? ` · ${current.duration_min} min` : live ? " · recording" : ""} ·{" "}
              {current.entries} entries
            </p>
          </div>
        </header>

        <section className="card">
          <div className="card-title">Note</div>
          <div className="inline">
            <input
              className="field"
              value={note}
              placeholder="e.g. studying OS"
              onChange={(e) => {
                setNote(e.target.value);
                setSaved(false);
              }}
              onKeyDown={(e) => e.key === "Enter" && saveNote()}
            />
            <button className="pill" onClick={saveNote} disabled={note === (current.note ?? "")}>
              {saved ? "Saved ✓" : "Save"}
            </button>
          </div>
        </section>

        <SessionReport key={`${current.id}-${current.entries}`} sessionId={current.id} />

        <button className="danger-row" onClick={remove} disabled={live}>
          <IconTrash size={18} /> Delete session
        </button>
      </div>
    );
  }

  // ---------- list view
  return (
    <div className="page">
      <header className="head">
        <div>
          <h1 className="title">Mood log</h1>
          <p className="subtitle">{sessions ? `${sessions.length} sessions` : "Loading…"}</p>
        </div>
        {sessions?.length > 0 && (
          <a className="icon-btn" href={csvUrl()} download onClick={(e) => openDownload(csvUrl(), e)}
            title="Export full mood log (CSV)">
            <IconDownload size={20} />
          </a>
        )}
      </header>

      {error && <div className="notice error">{error}</div>}
      {sessions && !sessions.length && (
        <div className="empty-state">
          <div className="empty-emoji"><IconList size={40} /></div>
          <p>No sessions yet.</p>
          <p className="muted">Start one on the Live tab.</p>
        </div>
      )}

      <div className="list">
        {sessions?.map((s) => (
          <SessionCard key={s.id} s={s} live={s.id === liveSession} onOpen={() => setOpenId(s.id)} />
        ))}
      </div>
    </div>
  );
}
