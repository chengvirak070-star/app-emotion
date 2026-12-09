import { useState } from "react";
import LivePage from "./LivePage.jsx";
import MoodLogPage from "./MoodLogPage.jsx";
import DailyPage from "./DailyPage.jsx";
import ModelPage from "./ModelPage.jsx";
import { IconCalendar, IconCamera, IconChip, IconList } from "./icons.jsx";
import { haptic } from "./telegram.js";

const TABS = [
  { id: "live", label: "Live", Icon: IconCamera },
  { id: "log", label: "Mood log", Icon: IconList },
  { id: "daily", label: "Daily", Icon: IconCalendar },
  { id: "model", label: "Model", Icon: IconChip },
];

export default function App() {
  const [tab, setTab] = useState("live");
  const [liveSession, setLiveSession] = useState(null);

  const go = (id) => {
    if (id !== tab) haptic("light");
    setTab(id);
    window.scrollTo({ top: 0 });
  };

  return (
    <div className="shell">
      <main className="screen">
        {/* Live stays mounted so the camera and logging keep running on other tabs. */}
        <div hidden={tab !== "live"}>
          <LivePage onSessionChange={setLiveSession} />
        </div>
        <div hidden={tab !== "log"}>
          <MoodLogPage active={tab === "log"} liveSession={liveSession} />
        </div>
        <div hidden={tab !== "daily"}>
          <DailyPage active={tab === "daily"} />
        </div>
        <div hidden={tab !== "model"}>
          <ModelPage active={tab === "model"} />
        </div>
      </main>

      <nav className="tabbar">
        {TABS.map(({ id, label, Icon }) => (
          <button key={id} className={tab === id ? "tabbtn on" : "tabbtn"} onClick={() => go(id)}>
            <span className="tabicon">
              <Icon />
              {id === "live" && liveSession != null && <span className="tabdot" />}
            </span>
            <span className="tablabel">{label}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}
