import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { MONO, SANS } from "../brand/fonts";
import { COLORS, SAFE_RECT } from "../brand/theme";
import { markKeywords, toDisplayCase } from "../lib/text";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// Short name of a piece, shown when the voice names it ("el libro"). Like the
// labels in Stupy Doo's videos: small, lowercase, next to the object.
export const PieceLabel: React.FC<{
  text: string;
  at: number;
  x: number;
  y: number;
  until?: number;
  // "pill": cream text on a dark pill. "plain": dark ink text, for light skies.
  variant?: "pill" | "plain";
}> = ({ text, at, x, y, until, variant = "pill" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < at || (until !== undefined && frame > until)) {
    return null;
  }
  const pop = spring({ frame: frame - at, fps, config: { damping: 14, stiffness: 180 } });
  const fade = until !== undefined ? interpolate(frame, [until - 6, until], [1, 0], clamp) : 1;
  return (
    <div
      style={{
        position: "absolute",
        left: x,
        top: y,
        translate: "-50% -50%",
        scale: String(interpolate(pop, [0, 1], [0.6, 1])),
        opacity: Math.min(pop, fade),
        whiteSpace: "nowrap",
        fontFamily: SANS,
        fontWeight: 900,
        fontSize: variant === "plain" ? 54 : 46,
        ...(variant === "plain"
          ? { color: "#2A211C", textShadow: "0 0 10px rgba(255,255,255,0.9), 0 0 3px rgba(255,255,255,1)" }
          : {
              padding: "10px 26px 14px",
              borderRadius: 999,
              backgroundColor: "rgba(8, 16, 21, 0.82)",
              border: `3px solid ${COLORS.gold}`,
              color: COLORS.cream,
            }),
      }}
    >
      {text}
    </div>
  );
};

// Cream archive card with typewriter text, for names, dates and sources.
export const ArchiveCard: React.FC<{ lines: string[]; at: number; until?: number; y?: number; tilt?: number }> = ({
  lines,
  at,
  until,
  y = 180,
  tilt = -2,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < at || (until !== undefined && frame > until)) {
    return null;
  }
  const enter = spring({ frame: frame - at, fps, config: { damping: 200 }, durationInFrames: 10 });
  const leave = until !== undefined ? interpolate(frame, [until - 8, until], [0, 1], clamp) : 0;
  const charsPerFrame = 1.6;
  let budget = Math.max(0, (frame - at - 4) * charsPerFrame);
  return (
    <div
      style={{
        position: "absolute",
        left: SAFE_RECT.x,
        top: y,
        width: SAFE_RECT.width - 40,
        padding: "22px 30px 26px",
        backgroundColor: "#F3E9D7",
        borderRadius: 10,
        boxShadow: "0 18px 40px rgba(0,0,0,0.45)",
        rotate: `${tilt}deg`,
        translate: `${interpolate(enter, [0, 1], [-700, 0]) + leave * -700}px 0px`,
        fontFamily: MONO,
        color: "#1B140F",
      }}
    >
      <div style={{ fontSize: 22, fontWeight: 700, letterSpacing: 4, color: COLORS.ember, borderBottom: "2px solid #C9B48C", paddingBottom: 8, marginBottom: 12 }}>
        ARCHIVO
      </div>
      {lines.map((line, i) => {
        const shown = line.slice(0, Math.max(0, Math.floor(budget)));
        budget -= line.length;
        return (
          <div key={i} style={{ fontSize: i === 0 ? 44 : 32, fontWeight: i === 0 ? 700 : 500, lineHeight: 1.25, minHeight: i === 0 ? 55 : 40 }}>
            {shown}
          </div>
        );
      })}
    </div>
  );
};

// A key phrase as a big caption (only for the words that matter).
export const KeyPhrase: React.FC<{ text: string; keywords?: string[]; from: number; to: number; y?: number; size?: number }> = ({
  text,
  keywords = [],
  from,
  to,
  y = 1300,
  size = 86,
}) => {
  const frame = useCurrentFrame();
  if (frame < from || frame > to) {
    return null;
  }
  const words = text.split(/\s+/).filter(Boolean);
  const marks = markKeywords(words, keywords);
  const pop = interpolate(frame, [from, from + 5], [1.12, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          left: SAFE_RECT.x,
          width: SAFE_RECT.width,
          top: y,
          translate: "0 -50%",
          scale: String(pop),
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          columnGap: size * 0.36,
          fontFamily: SANS,
          fontWeight: 900,
          fontSize: size,
          lineHeight: 1.08,
          textAlign: "center",
        }}
      >
        {words.map((word, i) => (
          <span
            key={`${i}-${word}`}
            style={{
              color: marks[i] ? COLORS.keyword : COLORS.white,
              WebkitTextStroke: `${Math.round(size * 0.12)}px #000`,
              paintOrder: "stroke fill",
              textShadow: "0 8px 22px rgba(0,0,0,0.5)",
            }}
          >
            {toDisplayCase(word)}
          </span>
        ))}
      </div>
    </AbsoluteFill>
  );
};

// Subtle paper grain over the whole frame, so flat colors don't look digital.
export const Grain: React.FC<{ opacity?: number }> = ({ opacity = 0.07 }) => (
  <AbsoluteFill style={{ pointerEvents: "none", opacity, mixBlendMode: "overlay" }}>
    <svg width="100%" height="100%">
      <filter id="grain">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" stitchTiles="stitch" />
        <feColorMatrix type="saturate" values="0" />
      </filter>
      <rect width="100%" height="100%" filter="url(#grain)" />
    </svg>
  </AbsoluteFill>
);

// Camera over a scene drawn in 1080x1920 coordinates. Each key says which
// point of the scene is at the center of the screen, and the zoom.
export type CameraKey = { frame: number; x: number; y: number; zoom: number };
export const Camera: React.FC<{ keys: CameraKey[]; children: React.ReactNode }> = ({ keys, children }) => {
  const frame = useCurrentFrame();
  const frames = keys.map((k) => k.frame);
  const ease = { ...clamp, easing: Easing.bezier(0.45, 0, 0.2, 1) };
  const x = keys.length > 1 ? interpolate(frame, frames, keys.map((k) => k.x), ease) : keys[0].x;
  const y = keys.length > 1 ? interpolate(frame, frames, keys.map((k) => k.y), ease) : keys[0].y;
  const zoom = keys.length > 1 ? interpolate(frame, frames, keys.map((k) => k.zoom), ease) : keys[0].zoom;
  return (
    <AbsoluteFill>
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute" }}>
        <g transform={`translate(${540 - x * zoom} ${960 - y * zoom}) scale(${zoom})`}>{children}</g>
      </svg>
    </AbsoluteFill>
  );
};

// Speech bubble in screen coordinates. (x, y) is the tip of the tail.
export const ScreenBubble: React.FC<{
  text: string;
  at: number;
  until: number;
  x: number;
  y: number;
  width?: number;
  tail?: "left" | "right";
  fontSize?: number;
}> = ({ text, at, until, x, y, width = 520, tail = "left", fontSize = 46 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < at || frame > until) {
    return null;
  }
  const pop = spring({ frame: frame - at, fps, config: { damping: 13, stiffness: 170 } });
  const fade = interpolate(frame, [until - 5, until], [1, 0], clamp);
  const left = tail === "left" ? x - 60 : x - width + 60;
  return (
    <div style={{ position: "absolute", left, top: y, width, opacity: fade, scale: String(interpolate(pop, [0, 1], [0.5, 1])), transformOrigin: `${x - left}px 0px`, translate: "0 -100%" }}>
      <div
        style={{
          backgroundColor: "#FBF6EC",
          border: "5px solid #2A211C",
          borderRadius: 34,
          padding: "22px 30px",
          fontFamily: SANS,
          fontWeight: 900,
          fontSize,
          lineHeight: 1.15,
          color: "#2A211C",
          textAlign: "center",
          marginBottom: 34,
        }}
      >
        {text}
      </div>
      <svg width={60} height={44} style={{ position: "absolute", bottom: 0, left: tail === "left" ? 40 : width - 100 }}>
        <path d={tail === "left" ? "M 4 0 L 20 42 L 44 0" : "M 16 0 L 40 42 L 56 0"} fill="#FBF6EC" stroke="#2A211C" strokeWidth={5} strokeLinejoin="round" />
        <rect x={0} y={0} width={60} height={5} fill="#FBF6EC" />
      </svg>
    </div>
  );
};

// A number that counts up, shown as a big pill (e.g. copies of the press).
export const CountUp: React.FC<{ from: number; to: number; at: number; until: number; suffix: string; y?: number }> = ({
  from,
  to,
  at,
  until,
  suffix,
  y = 330,
}) => {
  const frame = useCurrentFrame();
  if (frame < at || frame > until) {
    return null;
  }
  const value = Math.round(interpolate(frame, [at, at + 40], [from, to], { ...clamp, easing: Easing.in(Easing.quad) }));
  return (
    <div
      style={{
        position: "absolute",
        left: 540,
        top: y,
        translate: "-50% -50%",
        fontFamily: SANS,
        fontWeight: 900,
        fontSize: 92,
        color: COLORS.keyword,
        WebkitTextStroke: "12px #1B140F",
        paintOrder: "stroke fill",
        whiteSpace: "nowrap",
      }}
    >
      {value.toLocaleString("es-AR")} {suffix}
    </div>
  );
};

// Scoreboard: guessing scores, saying "no sé" doesn't.
export const Scoreboard: React.FC<{ at: number; until: number }> = ({ at, until }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < at || frame > until) {
    return null;
  }
  const enter = spring({ frame: frame - at, fps, config: { damping: 15 } });
  const row = (label: string, points: string, color: string, delay: number) => (
    <div
      style={{
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        padding: "14px 26px",
        borderRadius: 18,
        backgroundColor: color,
        opacity: interpolate(frame, [at + delay, at + delay + 6], [0, 1], clamp),
      }}
    >
      <span>{label}</span>
      <span style={{ fontSize: 64 }}>{points}</span>
    </div>
  );
  return (
    <div
      style={{
        position: "absolute",
        left: SAFE_RECT.x + 40,
        width: SAFE_RECT.width - 80,
        top: 250,
        padding: 22,
        borderRadius: 28,
        backgroundColor: "#FBF6EC",
        border: "5px solid #2A211C",
        display: "flex",
        flexDirection: "column",
        gap: 14,
        fontFamily: SANS,
        fontWeight: 900,
        fontSize: 52,
        color: "#2A211C",
        scale: String(interpolate(enter, [0, 1], [0.7, 1])),
        opacity: enter,
      }}
    >
      {row("ADIVINAR", "+1", "#BFE3A0", 4)}
      {row("«NO SÉ»", "0", "#E5DED0", 12)}
    </div>
  );
};

// Hearts popping (who will like whom).
export const Hearts: React.FC<{ at: number; until: number }> = ({ at, until }) => {
  const frame = useCurrentFrame();
  if (frame < at || frame > until) {
    return null;
  }
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <svg width={1080} height={1920} viewBox="0 0 1080 1920">
        {[0, 1, 2, 3, 4].map((i) => {
          const t = interpolate(frame, [at + i * 4, at + i * 4 + 26], [0, 1], clamp);
          if (t <= 0) {
            return null;
          }
          const x = 300 + i * 120;
          const y = 820 - t * 260 - (i % 2) * 60;
          return (
            <path
              key={i}
              d="M 0 18 C -30 -6 -18 -34 0 -16 C 18 -34 30 -6 0 18 Z"
              transform={`translate(${x} ${y}) scale(${2.4 * Math.sin(Math.min(1, t * 2) * Math.PI * 0.5)})`}
              fill="#E5484D"
              stroke="#2A211C"
              strokeWidth={2}
              opacity={1 - Math.max(0, t - 0.7) / 0.3}
            />
          );
        })}
      </svg>
    </AbsoluteFill>
  );
};

// A comment box that types a reply, for the call to action.
export const CommentBox: React.FC<{ text: string; at: number; until: number; y?: number }> = ({ text, at, until, y = 1100 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < at || frame > until) {
    return null;
  }
  const enter = spring({ frame: frame - at, fps, config: { damping: 16 } });
  const typed = text.slice(0, Math.max(0, Math.floor((frame - at - 6) * 0.6)));
  const cursor = Math.floor(frame / 8) % 2 === 0;
  return (
    <div
      style={{
        position: "absolute",
        left: SAFE_RECT.x + 20,
        width: SAFE_RECT.width - 40,
        top: y,
        display: "flex",
        alignItems: "center",
        gap: 18,
        padding: "18px 24px",
        borderRadius: 999,
        backgroundColor: "#FFFFFF",
        border: "4px solid #2A211C",
        fontFamily: SANS,
        fontWeight: 900,
        fontSize: 40,
        color: "#2A211C",
        translate: `0 ${interpolate(enter, [0, 1], [80, 0])}px`,
        opacity: enter,
      }}
    >
      <div style={{ width: 56, height: 56, borderRadius: 999, backgroundColor: COLORS.gold, flexShrink: 0 }} />
      <div style={{ flex: 1 }}>
        {typed || <span style={{ color: "#9AA3AE" }}>Añade un comentario...</span>}
        {cursor && typed ? "|" : ""}
      </div>
      <div style={{ width: 56, height: 56, borderRadius: 999, backgroundColor: "#3B5BBA", flexShrink: 0 }} />
    </div>
  );
};
