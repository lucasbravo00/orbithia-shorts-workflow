import type { Caption } from "@remotion/captions";
import { normalizeWord, normalizeWords } from "./text";

export const msToFrame = (ms: number, fps: number): number => Math.round((ms / 1000) * fps);

export const frameToMs = (frame: number, fps: number): number => (frame / fps) * 1000;

// Start time (ms) of the n-th occurrence (1-based) of a word or phrase in a
// transcript. Used to make diagrams and cuts land on the exact spoken word.
export const findWordMs = (
  captions: Caption[],
  phrase: string,
  occurrence = 1,
): number => {
  const target = normalizeWords(phrase);
  const words = captions.map((caption) => normalizeWord(caption.text));
  let found = 0;
  for (let start = 0; start + target.length <= words.length; start++) {
    const matches = target.every((word, offset) => words[start + offset] === word);
    if (matches) {
      found++;
      if (found === occurrence) {
        return captions[start].startMs;
      }
    }
  }
  throw new Error(`"${phrase}" (occurrence ${occurrence}) not found in transcript`);
};

// Same as findWordMs, converted to a frame number.
export const findWordFrame = (
  captions: Caption[],
  phrase: string,
  fps: number,
  occurrence = 1,
): number => msToFrame(findWordMs(captions, phrase, occurrence), fps);
