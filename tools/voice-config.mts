// ElevenLabs settings for the narrator voice.

// The voice to narrate with (a voice clone or a library voice). Set ELEVENLABS_VOICE_ID in .env
// next to ELEVENLABS_API_KEY; the tools load it with --env-file-if-exists=.env.
export const VOICE_ID = process.env.ELEVENLABS_VOICE_ID ?? "";
if (!VOICE_ID) {
  console.error("Missing ELEVENLABS_VOICE_ID. Add a line ELEVENLABS_VOICE_ID=... to the .env file in the project root.");
  process.exit(1);
}

// Eleven v4 keeps a clone's original accent when generating in the same
// language as its training samples (Spanish).
export const MODEL_ID = "eleven_v4";
export const LANGUAGE_CODE = "es";

export const VOICE_SETTINGS = {
  stability: 0.5,
  similarity_boost: 0.75,
  use_speaker_boost: true,
  // Only applies to Professional Voice Clones on eleven_v4. Raise it (e.g. 0.3) if the accent softens.
  clone_strength: 0,
};

// Pause after a word that ends a sentence (. ? ! …), in seconds. Longer
// silences are cut and shorter ones are padded. null keeps the original.
export const SENTENCE_PAUSE_S: number | null = 0.6;

// Any other pause longer than this is shortened to this length (seconds).
// null keeps the voice's natural pauses (commas, colons).
export const MAX_PAUSE_S: number | null = null;

// Speed of the voice, pitch preserved (1 = as generated, 0.92 = 8% slower).
// eleven_v4 has no speed setting, so the take is time-stretched afterwards.
export const VOICE_TEMPO = 1;

// Rioplatense ll and y (tools/sheismo.mts): the text sent to the voice spells them "sh" so a
// clone that reads them neutral says them the porteño way; the subtitles keep the normal
// spelling. Set it to false for any other accent.
export const SHORTS_SHEISMO = true;

// Words that the "sh" spelling turns into English ones, given a written stress so the voice
// reads them in Spanish ("shaves", from "llaves", was read as English).
export const SHEISMO_FIXES: Array<[string, string]> = [["shaves", "sháves"]];

// Text sent to the voice is rewritten with these pairs so the narrator reads
// them correctly. Captions show the rewritten form.
export const SPOKEN_REPLACEMENTS: Array<[string, string]> = [
  ["siglo XV", "siglo quince"],
];

// Names the voice should say differently from how they are written. Unlike
// SPOKEN_REPLACEMENTS, the subtitles keep the written form: each pair must have
// the same number of words, and the caption words are put back after alignment.
// Foreign names are spelled so the Spanish voice gets close to their own language
// (German: z is "ts", eu is "oi", final d is "t", h is a soft j, ei is "ai").
export const PRONUNCIATIONS: Array<[string, string]> = [
  ["Jacques Lacan", "Yacs Lacán"],
  ["Lacan", "Lacán"],
  ["Freud", "Fróid"],
  ["Nietzsche", "Niche"],
  ["Friedrich", "Frídrij"],
  ["Michel Foucault", "Michél Fucó"],
  ["Goethe", "Guete"],
];
