import type { Caption } from "@remotion/captions";
import { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { SANS } from "../brand/fonts";
import { COLORS, SAFE_RECT } from "../brand/theme";
import { toDisplayCase } from "../lib/text";

type Word = { text: string; startMs: number; endMs: number };
type Page = { words: Word[]; showFrom: number; showTo: number };

const SENTENCE_END = /[.?!…:]["»”)]*$/;

const buildPages = (captions: Caption[], maxWords: number, maxChars: number): Page[] => {
  const words = captions.map((c) => ({ text: c.text.trim(), startMs: c.startMs, endMs: c.endMs })).filter((w) => w.text);
  const groups: Word[][] = [];
  let current: Word[] = [];
  for (const word of words) {
    const previous = current[current.length - 1];
    const chars = current.reduce((sum, w) => sum + w.text.length + 1, 0) + word.text.length;
    if (previous && (current.length >= maxWords || chars > maxChars || word.startMs - previous.endMs > 350 || SENTENCE_END.test(previous.text))) {
      groups.push(current);
      current = [];
    }
    current.push(word);
  }
  if (current.length) {
    groups.push(current);
  }
  return groups.map((group, i) => {
    const next = groups[i + 1];
    const lastEnd = group[group.length - 1].endMs;
    return {
      words: group,
      showFrom: group[0].startMs - 80,
      showTo: next ? Math.min(next[0].startMs - 80, lastEnd + 500) : lastEnd + 600,
    };
  });
};

// Subtitles of the narration. The whole phrase shows in white and each word is
// painted yellow from left to right while it is spoken.
export const PaintedSubtitles: React.FC<{
  captions: Caption[];
  centerY?: number;
  fontSize?: number;
  maxWords?: number;
  maxChars?: number;
}> = ({ captions, centerY = 1340, fontSize = 74, maxWords = 4, maxChars = 22 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const nowMs = (frame / fps) * 1000;
  const pages = useMemo(() => buildPages(captions, maxWords, maxChars), [captions, maxWords, maxChars]);
  const page = pages.find((p) => nowMs >= p.showFrom && nowMs < p.showTo);
  if (!page) {
    return null;
  }
  const stroke = Math.round(fontSize * 0.14);
  const wordStyle: React.CSSProperties = {
    WebkitTextStroke: `${stroke}px #1B140F`,
    paintOrder: "stroke fill",
    whiteSpace: "nowrap",
  };
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          left: SAFE_RECT.x,
          width: SAFE_RECT.width,
          top: centerY,
          translate: "0 -50%",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          columnGap: fontSize * 0.32,
          rowGap: fontSize * 0.06,
          fontFamily: SANS,
          fontWeight: 900,
          fontSize,
          lineHeight: 1.1,
          textAlign: "center",
          filter: "drop-shadow(0 6px 14px rgba(0,0,0,0.35))",
        }}
      >
        {page.words.map((word) => {
          const progress = Math.max(0, Math.min(1, (nowMs - word.startMs) / Math.max(80, word.endMs - word.startMs)));
          const text = toDisplayCase(word.text);
          return (
            <span key={`${word.startMs}-${word.text}`} style={{ position: "relative", display: "inline-block" }}>
              <span style={{ ...wordStyle, color: COLORS.white }}>{text}</span>
              <span
                style={{
                  ...wordStyle,
                  position: "absolute",
                  left: 0,
                  top: 0,
                  color: COLORS.keyword,
                  clipPath: `inset(-20% ${(1 - progress) * 100}% -20% -10%)`,
                }}
              >
                {text}
              </span>
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
