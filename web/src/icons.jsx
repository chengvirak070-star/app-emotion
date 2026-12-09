import { COLORS } from "./api.js";

// Line-style face icons, one per emotion (plus "None" = no face, "Idle" = camera off).
const FACES = {
  Happy: { mouth: <path d="M8 14.2c1 1.6 2.4 2.4 4 2.4s3-.8 4-2.4" /> },
  Sad: { mouth: <path d="M8 16.8c1-1.5 2.4-2.2 4-2.2s3 .7 4 2.2" /> },
  Angry: {
    brows: <path d="M7.2 8l3.3 1.6M16.8 8l-3.3 1.6" />,
    mouth: <path d="M8.6 16.5c.9-.9 2.1-1.4 3.4-1.4s2.5.5 3.4 1.4" />,
    eyeY: 11,
  },
  Surprised: { mouth: <circle cx="12" cy="15.6" r="2.1" />, brows: <path d="M7.5 7.2c.8-.6 1.8-.8 2.8-.6M16.5 7.2c-.8-.6-1.8-.8-2.8-.6" /> },
  Neutral: { mouth: <path d="M8.5 15.5h7" /> },
  None: { mouth: <path d="M9 15.5h6" />, dashed: true },
  Idle: { mouth: <path d="M10 15.5h4" />, closed: true },
};

export function EmotionIcon({ emotion, size = 22, color }) {
  const f = FACES[emotion] || FACES.Neutral;
  const c = color || COLORS[emotion] || "currentColor";
  const ey = f.eyeY || 10;
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={c} strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-label={emotion} role="img" style={{ flexShrink: 0 }}>
      <circle cx="12" cy="12" r="10" strokeDasharray={f.dashed ? "3 3" : undefined} />
      {f.closed ? (
        <path d="M7.8 10.2h2.6M13.6 10.2h2.6" />
      ) : (
        <>
          <circle cx="9" cy={ey} r="1.15" fill={c} stroke="none" />
          <circle cx="15" cy={ey} r="1.15" fill={c} stroke="none" />
        </>
      )}
      {f.brows}
      {f.mouth}
    </svg>
  );
}

// Small stroke icons (24x24) so the tab bar looks like a native app.
const Svg = ({ children, size = 24 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

export const IconCamera = (p) => (
  <Svg {...p}>
    <path d="M23 7l-7 5 7 5V7z" />
    <rect x="1" y="5" width="15" height="14" rx="3" />
  </Svg>
);
export const IconList = (p) => (
  <Svg {...p}>
    <path d="M8 6h13M8 12h13M8 18h13" />
    <circle cx="3.5" cy="6" r="1" />
    <circle cx="3.5" cy="12" r="1" />
    <circle cx="3.5" cy="18" r="1" />
  </Svg>
);
export const IconCalendar = (p) => (
  <Svg {...p}>
    <rect x="3" y="4" width="18" height="18" rx="3" />
    <path d="M16 2v4M8 2v4M3 10h18" />
  </Svg>
);
export const IconChip = (p) => (
  <Svg {...p}>
    <rect x="5" y="5" width="14" height="14" rx="3" />
    <path d="M9 1v4M15 1v4M9 19v4M15 19v4M1 9h4M1 15h4M19 9h4M19 15h4" />
  </Svg>
);
export const IconBack = (p) => (
  <Svg {...p}>
    <path d="M15 18l-6-6 6-6" />
  </Svg>
);
export const IconChevron = (p) => (
  <Svg {...p}>
    <path d="M9 18l6-6-6-6" />
  </Svg>
);
export const IconDownload = (p) => (
  <Svg {...p}>
    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3" />
  </Svg>
);
export const IconTrash = (p) => (
  <Svg {...p}>
    <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
  </Svg>
);
export const IconVideoOff = (p) => (
  <Svg {...p}>
    <path d="M16 16v1a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2m5.66 0H14a2 2 0 0 1 2 2v3.34l1 1L23 7v10M1 1l22 22" />
  </Svg>
);
export const IconLock = (p) => (
  <Svg {...p}>
    <rect x="3" y="11" width="18" height="11" rx="2" />
    <path d="M7 11V7a5 5 0 0 1 10 0v4" />
  </Svg>
);
