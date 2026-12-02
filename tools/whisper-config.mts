import path from "node:path";

// Whisper.cpp 1.5.5 builds with plain `make` (1.7.3+ needs cmake) and supports
// token-level (DTW) timestamps, which we need for word-by-word captions.
export const WHISPER_CPP_VERSION = "1.5.5";

// Multilingual model (not an `.en` model): the narration is in Spanish.
export const WHISPER_MODEL = "medium" as const;

export const WHISPER_LANGUAGE = "es" as const;

export const WHISPER_PATH = path.join(process.cwd(), "whisper.cpp");
