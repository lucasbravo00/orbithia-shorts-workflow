// Rioplatense (porteño) ll and y. A voice clone often reads them neutral, so the text sent to the voice
// spells them "sh": "ll" and a "y" before a vowel in the same word ("llamada" -> "shamada",
// "yo" -> "sho"). The conjunction "y" and a final "y" ("hoy", "muy") stay. Case is kept:
// "Llamaba" -> "Shamaba". Text inside [tags] is left alone.
//
// A word spelled with "sh" looks foreign to the voice, which then reads its silent h as a
// Spanish j ("hasha" sounded "jasha"), so the silent h of those words is dropped first:
// "haya" -> "asha", "hallar" -> "ashar" ("ch" keeps its h).

const SOUND = /ll|y(?=[aeiouáéíóú])/gi;

const word = (w: string): string => {
  if (!/ll|y(?=[aeiouáéíóú])/i.test(w)) return w;
  let bare = w.replace(/(?<![cC])[hH]/g, "");
  if (/^\p{Lu}/u.test(w) && bare.length > 0) bare = bare[0].toUpperCase() + bare.slice(1);
  return bare.replace(SOUND, (m) => (m[0] === m[0].toUpperCase() ? (m.length === 2 && m[1] === "L" ? "SH" : "Sh") : "sh"));
};

/** Respell ll and y as "sh" outside [tags]; `fixes` then rewrite whole words that came out English. */
export const sheismo = (text: string, fixes: Array<[string, string]> = []): string => {
  let out = text
    .split(/(\[[^\]]*\])/)
    .map((chunk) => (chunk.startsWith("[") ? chunk : chunk.replace(/\p{L}+/gu, word)))
    .join("");
  for (const [english, spanish] of fixes) {
    out = out.replace(new RegExp(`\\b${english}\\b`, "g"), spanish);
  }
  return out;
};
