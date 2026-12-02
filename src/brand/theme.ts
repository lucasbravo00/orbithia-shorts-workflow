// Orbithia brand kit: format, colors and safe zones for YouTube Shorts.
// Colors marked "logo" were sampled from the channel logo.

export const VIDEO = {
  width: 1080,
  height: 1920,
  fps: 30,
} as const;

export const COLORS = {
  // Base
  night: "#0E171E", // logo background
  nightDeep: "#081015",
  nightSoft: "#16232D",
  gold: "#CFA569", // logo gold
  goldLight: "#E7C993",
  goldDark: "#9C7A45",
  // Warm accents
  ochre: "#C8862E",
  orange: "#D9692B",
  ember: "#A8461E",
  // Text
  cream: "#F3E9D7",
  white: "#FFFFFF",
  keyword: "#FFD23F", // caption keyword yellow
  outline: "#000000",
} as const;

export type BrandColor = keyof typeof COLORS;

// YouTube Shorts UI covers the bottom ~20% (title, channel, music) and a
// column of buttons on the right edge. Nothing important goes there.
export const SAFE_ZONE = {
  top: 140,
  bottom: Math.round(VIDEO.height * 0.2), // 384 px
  left: 64,
  right: 168,
} as const;

// The rectangle where text and key visuals can live.
export const SAFE_RECT = {
  x: SAFE_ZONE.left,
  y: SAFE_ZONE.top,
  width: VIDEO.width - SAFE_ZONE.left - SAFE_ZONE.right, // 848 px
  height: VIDEO.height - SAFE_ZONE.top - SAFE_ZONE.bottom, // 1396 px
  centerX: SAFE_ZONE.left + (VIDEO.width - SAFE_ZONE.left - SAFE_ZONE.right) / 2, // 488 px
} as const;

// Default vertical anchors (px from the top) for recurring elements.
export const LAYOUT = {
  hookCenterY: 760,
  captionCenterY: 1250,
} as const;
