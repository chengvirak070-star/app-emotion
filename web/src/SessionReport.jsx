import { useEffect, useState } from "react";
import { api, COLORS, csvUrl } from "./api.js";
import { SharePie, ShareBar, Timeline } from "./charts.jsx";
import { EmotionIcon, IconDownload } from "./icons.jsx";
import { openDownload } from "./telegram.js";

export default function SessionReport({ sessionId }) {
  const [data, setData] = useState(null);
  const [kind, setKind] = useState("pie");
  const [error, setError] = useState(null);

  useEffect(() => {
    setData(null);
    api.entries(sessionId).then(setData).catch((e) => setError(e.message));
  }, [sessionId]);

  if (error) return <div className="notice error">{error}</div>;
  if (!data) return <div className="card muted">Loading…</div>;

  const top = [...data.share].sort((a, b) => b.entries - a.entries)[0];

  return (
    <div className="report">
      {top?.entries > 0 && (
        <div className="highlight" style={{ "--accent": COLORS[top.emotion] }}>
          <span className="highlight-emoji"><EmotionIcon emotion={top.emotion} size={30} /></span>
          <span>
            Mostly <b>{top.emotion}</b> · {top.percent}% of the time
          </span>
        </div>
      )}

      <section className="card">
        <div className="card-row">
          <div className="card-title">Time in each emotion</div>
          <div className="seg">
            <button className={kind === "pie" ? "on" : ""} onClick={() => setKind("pie")}>Pie</button>
            <button className={kind === "bar" ? "on" : ""} onClick={() => setKind("bar")}>Bar</button>
          </div>
        </div>
        {kind === "pie" ? <SharePie share={data.share} /> : <ShareBar share={data.share} />}
      </section>

      <section className="card">
        <div className="card-row">
          <div className="card-title">Mood timeline</div>
          <span className="muted small">{data.entries.length} entries</span>
        </div>
        <Timeline entries={data.entries} />
      </section>

      <a className="pill wide" href={csvUrl(sessionId)} download onClick={(e) => openDownload(csvUrl(sessionId), e)}>
        <IconDownload size={18} /> Download CSV
      </a>
    </div>
  );
}
