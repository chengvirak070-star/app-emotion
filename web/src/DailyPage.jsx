import { useEffect, useState } from "react";
import { api, COLORS } from "./api.js";
import { DailyChart } from "./charts.jsx";
import { EmotionIcon, IconCalendar } from "./icons.jsx";

const pretty = (day) =>
  new Date(`${day}T12:00:00`).toLocaleDateString([], { weekday: "short", month: "short", day: "numeric" });

export default function DailyPage({ active }) {
  const [days, setDays] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (active) api.daily().then(setDays).catch((e) => setError(e.message));
  }, [active]);

  return (
    <div className="page">
      <header className="head">
        <div>
          <h1 className="title">Daily</h1>
          <p className="subtitle">Your dominant mood each day</p>
        </div>
      </header>

      {error && <div className="notice error">{error}</div>}
      {days && !days.length && (
        <div className="empty-state">
          <div className="empty-emoji"><IconCalendar size={40} /></div>
          <p>No mood entries yet.</p>
        </div>
      )}

      {days?.length > 0 && (
        <>
          <section className="card">
            <div className="card-title">Share of each emotion</div>
            <DailyChart days={days} />
          </section>

          <div className="list">
            {[...days].reverse().map((d) => (
              <div className="row-card static" key={d.day}>
                <span className="row-emoji" style={{ background: `${COLORS[d.dominant]}22` }}>
                  <EmotionIcon emotion={d.dominant} size={26} />
                </span>
                <span className="row-main">
                  <span className="row-title">{pretty(d.day)}</span>
                  <span className="row-sub">{d.minutes} min logged</span>
                </span>
                <span className="row-right">
                  <span className="row-title" style={{ color: COLORS[d.dominant] }}>{d.dominant}</span>
                  <span className="row-sub">{d.percent[d.dominant]}%</span>
                </span>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
