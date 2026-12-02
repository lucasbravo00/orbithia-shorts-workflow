// Brand fonts, loaded through @remotion/google-fonts (rendering waits for them).
// Cinzel: Roman capitals in line with the ORBITHIA wordmark, for titles and hooks.
// Montserrat Black: heavy sans for captions and calls to action.
import { loadFont as loadCinzel } from "@remotion/google-fonts/Cinzel";
import { loadFont as loadPlexMono } from "@remotion/google-fonts/IBMPlexMono";
import { loadFont as loadMontserrat } from "@remotion/google-fonts/Montserrat";

export const { fontFamily: SERIF } = loadCinzel("normal", {
  weights: ["600", "700", "900"],
  subsets: ["latin"],
});

// Only weight 900: in parallel renders, lighter weights sometimes failed to load
// in some browser tabs and the text vanished for those frames.
export const { fontFamily: SANS } = loadMontserrat("normal", {
  weights: ["900"],
  subsets: ["latin"],
});

// Typewriter text on archive cards (sources, dates, names).
export const { fontFamily: MONO } = loadPlexMono("normal", {
  weights: ["500", "700"],
  subsets: ["latin"],
});
