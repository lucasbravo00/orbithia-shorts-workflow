// Holds rendering in each browser tab until the brand fonts are really usable.
// In a parallel render some tabs drew frames before a font weight was ready, and
// that text vanished for those frames. If the fonts never load, the render fails
// loudly instead of producing frames with missing text.
import { useEffect, useState } from "react";
import { cancelRender, continueRender, delayRender } from "remotion";
import { MONO, SANS, SERIF } from "./fonts";

const REQUIRED = [`900 64px "${SANS}"`, `500 32px "${MONO}"`, `700 32px "${MONO}"`, `700 48px "${SERIF}"`];
const SAMPLE = "AÁáÑñ¿?«»0123";

// `extra` adds fonts a style needs on top of the brand ones, as CSS font
// shorthands (for example `400 32px "Share Tech Mono"`).
export const FontGate: React.FC<{ extra?: string[] }> = ({ extra = [] }) => {
  const [handle] = useState(() => delayRender("Waiting for brand fonts"));
  const required = [...REQUIRED, ...extra];
  const key = required.join("|");
  useEffect(() => {
    const fonts = key.split("|");
    const attempt = async (tries: number): Promise<void> => {
      const loaded = await Promise.all(fonts.map((font) => document.fonts.load(font, SAMPLE)));
      if (loaded.every((faces) => faces.length > 0) && fonts.every((font) => document.fonts.check(font, SAMPLE))) {
        continueRender(handle);
        return;
      }
      if (tries >= 8) {
        cancelRender(new Error(`Brand fonts did not load: ${fonts.join(", ")}`));
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 400));
      return attempt(tries + 1);
    };
    attempt(0).catch((error) => cancelRender(error));
  }, [handle, key]);
  return null;
};
