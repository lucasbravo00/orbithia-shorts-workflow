// Transcribes a narration file from audio/ into word-level captions.
//
// Usage: npm run transcribe -- short-01
//   input:  audio/short-01.(m4a|mp3|wav|aac|flac|ogg|mp4|mov)
//   output: src/transcripts/short-01.json (Caption[] from @remotion/captions)
//
// Timestamps are relative to the start of the audio file.
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { toCaptions, transcribe } from "@remotion/install-whisper-cpp";
import {
  WHISPER_CPP_VERSION,
  WHISPER_LANGUAGE,
  WHISPER_MODEL,
  WHISPER_PATH,
} from "./whisper-config.mts";

const AUDIO_DIR = path.join(process.cwd(), "audio");
const OUTPUT_DIR = path.join(process.cwd(), "src", "transcripts");
const AUDIO_EXTENSIONS = [".m4a", ".mp3", ".wav", ".aac", ".flac", ".ogg", ".mp4", ".mov"];

const slug = process.argv[2];
if (!slug) {
  console.error("Usage: npm run transcribe -- <name>   (example: short-01)");
  process.exit(1);
}

const sourceFile = readdirSync(AUDIO_DIR).find(
  (file) =>
    path.parse(file).name === slug &&
    AUDIO_EXTENSIONS.includes(path.extname(file).toLowerCase()),
);
if (!sourceFile) {
  console.error(`No audio file named "${slug}" found in ${AUDIO_DIR}`);
  process.exit(1);
}

const inputPath = path.join(AUDIO_DIR, sourceFile);
const wavPath = path.join(AUDIO_DIR, `${slug}.16k.wav`);

// Whisper.cpp needs 16 kHz, 16-bit, mono WAV. Remotion ships its own ffmpeg.
execFileSync(
  "npx",
  ["remotion", "ffmpeg", "-y", "-i", inputPath, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wavPath],
  { stdio: "inherit" },
);

const whisperCppOutput = await transcribe({
  inputPath: wavPath,
  whisperPath: WHISPER_PATH,
  whisperCppVersion: WHISPER_CPP_VERSION,
  model: WHISPER_MODEL,
  language: WHISPER_LANGUAGE,
  tokenLevelTimestamps: true,
  splitOnWord: true,
});

const { captions } = toCaptions({ whisperCppOutput });

if (!existsSync(OUTPUT_DIR)) {
  mkdirSync(OUTPUT_DIR, { recursive: true });
}
const outputPath = path.join(OUTPUT_DIR, `${slug}.json`);
writeFileSync(outputPath, JSON.stringify(captions, null, 2) + "\n");
rmSync(wavPath);

console.log(`\n${captions.length} words written to ${path.relative(process.cwd(), outputPath)}\n`);
console.log(captions.map((caption) => caption.text).join(""));
