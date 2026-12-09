import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CLASSES, COLORS, fmtTime } from "./api.js";
import { EmotionIcon } from "./icons.jsx";

const Empty = ({ text }) => <div className="empty">{text}</div>;

// FR8: % of session time in each emotion (each log entry = one equal 2-second slice)
export function SharePie({ share }) {
  const data = share.filter((d) => d.entries > 0);
  if (!data.length) return <Empty text="No entries in this session" />;
  return (
    <div className="pie-wrap">
      <ResponsiveContainer width="100%" height={200}>
        <PieChart>
          <Pie
            data={data}
            dataKey="entries"
            nameKey="emotion"
            innerRadius="62%"
            outerRadius="95%"
            paddingAngle={2}
            cornerRadius={6}
            stroke="none"
            isAnimationActive={false}
          >
            {data.map((d) => (
              <Cell key={d.emotion} fill={COLORS[d.emotion]} />
            ))}
          </Pie>
          <Tooltip formatter={(v, n, p) => [`${p.payload.percent}%`, n]} />
        </PieChart>
      </ResponsiveContainer>
      <div className="legend">
        {[...data].sort((a, b) => b.entries - a.entries).map((d) => (
          <div className="legend-row" key={d.emotion}>
            <span className="legend-dot" style={{ background: COLORS[d.emotion] }} />
            <span className="with-icon"><EmotionIcon emotion={d.emotion} size={18} /> {d.emotion}</span>
            <b>{Math.round(d.percent)}%</b>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ShareBar({ share }) {
  if (!share.some((d) => d.entries > 0)) return <Empty text="No entries in this session" />;
  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={share} margin={{ top: 20, right: 10, left: -10, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="emotion" />
        <YAxis unit="%" domain={[0, 100]} />
        <Tooltip formatter={(v) => `${v}%`} />
        <Bar dataKey="percent" isAnimationActive={false} label={{ position: "top", formatter: (v) => `${v}%` }}>
          {share.map((d) => (
            <Cell key={d.emotion} fill={COLORS[d.emotion]} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

// FR9: emotion over time; dot size = confidence
export function Timeline({ entries }) {
  if (!entries.length) return <Empty text="No entries in this session" />;
  const points = entries.map((e) => ({
    t: new Date(e.time).getTime(),
    y: CLASSES.indexOf(e.emotion),
    emotion: e.emotion,
    confidence: e.confidence,
    z: 40 + e.confidence * 120,
  }));
  return (
    <ResponsiveContainer width="100%" height={280}>
      <ScatterChart margin={{ top: 10, right: 20, left: 10, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          dataKey="t"
          type="number"
          domain={["dataMin", "dataMax"]}
          tickFormatter={(t) => fmtTime(t)}
          scale="time"
        />
        <YAxis
          dataKey="y"
          type="number"
          domain={[-0.5, CLASSES.length - 0.5]}
          ticks={CLASSES.map((_, i) => i)}
          tickFormatter={(i) => CLASSES[i]}
          width={80}
        />
        <Tooltip
          content={({ payload }) =>
            payload?.length ? (
              <div className="tooltip">
                <b style={{ color: COLORS[payload[0].payload.emotion] }}>{payload[0].payload.emotion}</b>
                <div>{fmtTime(payload[0].payload.t)}</div>
                <div>confidence {(payload[0].payload.confidence * 100).toFixed(0)}%</div>
              </div>
            ) : null
          }
        />
        {CLASSES.map((c) => (
          <Scatter
            key={c}
            name={c}
            data={points.filter((p) => p.emotion === c)}
            fill={COLORS[c]}
            isAnimationActive={false}
          />
        ))}
      </ScatterChart>
    </ResponsiveContainer>
  );
}

// FR11: share of each emotion per day
export function DailyChart({ days }) {
  if (!days.length) return <Empty text="No mood entries yet" />;
  const data = days.map((d) => ({ day: d.day, ...d.percent }));
  return (
    <ResponsiveContainer width="100%" height={340}>
      <BarChart data={data} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="day" />
        <YAxis unit="%" domain={[0, 100]} />
        <Tooltip formatter={(v) => `${v}%`} />
        <Legend />
        {CLASSES.map((c) => (
          <Bar key={c} dataKey={c} stackId="a" fill={COLORS[c]} isAnimationActive={false} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
