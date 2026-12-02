// Generates the narration of a short with the ElevenLabs voice clone, plus
// word-level timestamps taken from ElevenLabs' character alignment.
//
// Usage:
//   npm run voiceover -- short-01                 full script -> audio/short-01.mp3 + src/transcripts/short-01.json
//                                                 (audio/short-01.raw.mp3 keeps the untrimmed take)
//   npm run voiceover -- short-01 --sentences 4   first 4 sentences -> audio/short-01.preview.mp3 (cheap test)
//   npm run voiceover -- --text "Hola." --out voice-test   any text -> audio/voice-test.mp3
//   add --reuse to re-trim the last take without calling the API
//
// Needs ELEVENLABS_API_KEY in .env (git-ignored).
import { execFileSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import type { Caption } from "@remotion/captions";
import {
  LANGUAGE_CODE,
  MAX_PAUSE_S,
  MODEL_ID,
  PRONUNCIATIONS,
  SENTENCE_PAUSE_S,
  SHORTS_SHEISMO,
  SPOKEN_REPLACEMENTS,
  VOICE_ID,
  VOICE_SETTINGS,
  VOICE_TEMPO,
  SHEISMO_FIXES,
} from "./voice-config.mts";
import { sheismo } from "./sheismo.mts";

type Alignment = {
  characters: string[];
  character_start_times_seconds: number[];
  character_end_times_seconds: number[];
};

const args = process.argv.slice(2);
const flag = (name: string): string | undefined => {
  const index = args.indexOf(name);
  return index >= 0 ? args[index + 1] : undefined;
};

const apiKey = process.env.ELEVENLABS_API_KEY;
if (!apiKey) {
  console.error("Missing ELEVENLABS_API_KEY. Add a line ELEVENLABS_API_KEY=... to the .env file in the project root.");
  process.exit(1);
}

const readRecordingText = (slug: string): string => {
  const file = path.join(process.cwd(), "scripts", `${slug}.md`);
  const markdown = readFileSync(file, "utf8");
  // The recording block is the first "> " line under "## Texto para grabar"
  // (other quotes in the file, such as status notes, are ignored).
  const lines = markdown.split("\n");
  const section = lines.findIndex((l) => /^##\s+Texto para grabar/i.test(l));
  const line = lines.slice(section >= 0 ? section + 1 : 0).find((l) => l.startsWith("> "));
  if (!line) {
    throw new Error(`No recording text ("> " block) found in ${file}`);
  }
  return line.slice(2).trim();
};

const splitSentences = (text: string): string[] =>
  text.split(/(?<=[.?!»])\s+(?=[A-ZÁÉÍÓÚÑ¿«])/).filter(Boolean);

const slug = args[0] && !args[0].startsWith("--") ? args[0] : undefined;
const customText = flag("--text");
const sentenceCount = flag("--sentences");

let text: string;
let outName: string;
let writeTranscript = false;
if (customText) {
  text = customText;
  outName = flag("--out") ?? "voice-test";
} else if (slug) {
  const full = readRecordingText(slug);
  if (sentenceCount) {
    text = splitSentences(full).slice(0, Number(sentenceCount)).join(" ");
    outName = `${slug}.preview`;
  } else {
    text = full;
    outName = slug;
    writeTranscript = true;
  }
} else {
  console.error('Usage: npm run voiceover -- short-01 [--sentences N]  |  npm run voiceover -- --text "..." --out name');
  process.exit(1);
}

for (const [written, spoken] of [...SPOKEN_REPLACEMENTS, ...PRONUNCIATIONS]) {
  text = text.split(written).join(spoken);
}
// Porteño ll and y: respelled word by word, so the captions can take back the written words.
const beforeSheismo = text.split(/\s+/).filter(Boolean);
if (SHORTS_SHEISMO) {
  text = sheismo(text, SHEISMO_FIXES);
}

const audioDir = path.join(process.cwd(), "audio");
if (!existsSync(audioDir)) {
  mkdirSync(audioDir, { recursive: true });
}
const rawPath = path.join(audioDir, `${outName}.raw.mp3`);
const alignmentPath = path.join(audioDir, `${outName}.alignment.json`);
const audioPath = path.join(audioDir, `${outName}.mp3`);

// --reuse re-processes the last take (pauses, captions) without calling the API.
let result: { audio_base64?: string; alignment?: Alignment };
if (args.includes("--reuse")) {
  if (!existsSync(rawPath) || !existsSync(alignmentPath)) {
    console.error(`--reuse needs ${path.relative(process.cwd(), rawPath)} and ${path.relative(process.cwd(), alignmentPath)}`);
    process.exit(1);
  }
  result = { alignment: JSON.parse(readFileSync(alignmentPath, "utf8")).alignment as Alignment };
  console.log(`Reusing ${path.relative(process.cwd(), rawPath)}`);
} else {
  const response = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${VOICE_ID}/with-timestamps`, {
    method: "POST",
    headers: { "xi-api-key": apiKey, "Content-Type": "application/json" },
    body: JSON.stringify({
      text,
      model_id: MODEL_ID,
      language_code: LANGUAGE_CODE,
      voice_settings: VOICE_SETTINGS,
    }),
  });
  if (!response.ok) {
    console.error(`ElevenLabs error ${response.status}: ${await response.text()}`);
    process.exit(1);
  }
  result = (await response.json()) as { audio_base64: string; alignment?: Alignment };
  writeFileSync(rawPath, Buffer.from(result.audio_base64 ?? "", "base64"));
  writeFileSync(alignmentPath, JSON.stringify({ text, alignment: result.alignment ?? null }) + "\n");
  console.log(`Raw audio: ${path.relative(process.cwd(), rawPath)} (${text.length} characters)`);
}

if (!result.alignment) {
  copyFileSync(rawPath, audioPath);
  console.warn("No alignment returned; pauses were not trimmed and captions were not written.");
  process.exit(0);
}

// Group characters into words (times in seconds).
type Word = { text: string; start: number; end: number };
const { characters, character_start_times_seconds: starts, character_end_times_seconds: ends } = result.alignment;
const words: Word[] = [];
let current = "";
let currentStart = 0;
let currentEnd = 0;
const flush = () => {
  if (current.length > 0) {
    words.push({ text: current, start: currentStart, end: currentEnd });
    current = "";
  }
};
characters.forEach((character, index) => {
  if (/\s/.test(character)) {
    flush();
    return;
  }
  if (current.length === 0) {
    currentStart = starts[index];
  }
  current += character;
  currentEnd = ends[index];
});
flush();

const ffprobe = path.join(process.cwd(), "tools", "bin", "ffprobe");
const ffmpeg = path.join(process.cwd(), "tools", "bin", "ffmpeg");

// Optional slow-down of the voice, pitch preserved (--tempo overrides the config).
// Word times scale by 1 / tempo.
const tempoArg = flag("--tempo");
const tempo = tempoArg ? Number(tempoArg) : VOICE_TEMPO;
let sourcePath = rawPath;
if (tempo !== 1) {
  sourcePath = path.join(audioDir, `${outName}.stretched.wav`);
  execFileSync(ffmpeg, ["-y", "-loglevel", "error", "-i", rawPath, "-af", `atempo=${tempo},aformat=channel_layouts=mono`, sourcePath]);
  for (const w of words) {
    w.start /= tempo;
    w.end /= tempo;
  }
}
const rawDuration = Number(
  execFileSync(ffprobe, ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", sourcePath]).toString().trim(),
);

// Re-time pauses. Real silences are found in the audio (ElevenLabs alignment
// stretches word ends into pauses, so it underestimates them).
// - Sentence ends (. ? ! …): the longest silence between that word and the next
//   one is set to SENTENCE_PAUSE_S, cutting or padding. Taking the longest one
//   avoids mistaking a consonant's short silence inside the word for the pause.
// - Any other silence longer than MAX_PAUSE_S is shortened (null keeps them).
// Words are never cut.
type Piece = { kind: "audio"; from: number; to: number } | { kind: "silence"; duration: number };
const pieces: Piece[] = [];
const SENTENCE_END = /[.?!…]["»”)]*$/;
if (MAX_PAUSE_S !== null || SENTENCE_PAUSE_S !== null) {
  const log = execFileSync(
    "sh",
    ["-c", `"${ffmpeg}" -hide_banner -i "${sourcePath}" -af silencedetect=noise=-40dB:d=0.06 -f null - 2>&1`],
  ).toString();
  const silenceStarts = [...log.matchAll(/silence_start: ([\d.]+)/g)].map((m) => Number(m[1]));
  const silenceEnds = [...log.matchAll(/silence_end: ([\d.]+)/g)].map((m) => Number(m[1]));
  const silences = silenceStarts.map((start, i) => ({ start, end: silenceEnds[i] ?? rawDuration }));

  type Gap = { start: number; end: number; target: number | null; sentence: boolean };
  const sentenceSilences = new Set<number>();
  const synthetic: Gap[] = [];
  if (SENTENCE_PAUSE_S !== null) {
    words.forEach((w, i) => {
      if (i >= words.length - 1 || !SENTENCE_END.test(w.text)) {
        return;
      }
      const low = w.start;
      const high = words[i + 1].start;
      let best = -1;
      let bestLength = 0;
      silences.forEach((silence, k) => {
        const overlaps = Math.min(silence.end, high) - Math.max(silence.start, low) > 0;
        const length = silence.end - silence.start;
        if (overlaps && length > bestLength) {
          best = k;
          bestLength = length;
        }
      });
      if (best >= 0) {
        sentenceSilences.add(best);
      } else {
        const point = (w.end + words[i + 1].start) / 2;
        synthetic.push({ start: point, end: point, target: SENTENCE_PAUSE_S, sentence: true });
      }
    });
  }
  const gaps: Gap[] = [
    ...silences.map((silence, k) => ({
      ...silence,
      sentence: sentenceSilences.has(k),
      target: sentenceSilences.has(k) ? SENTENCE_PAUSE_S : MAX_PAUSE_S,
    })),
    ...synthetic,
  ].sort((x, y) => x.start - y.start);

  let cursor = 0;
  for (const gap of gaps) {
    const length = gap.end - gap.start;
    if (gap.start <= 0.01) {
      // Leading silence: keep only a few milliseconds.
      cursor = Math.max(0, gap.end - 0.05);
      continue;
    }
    if (gap.end >= rawDuration - 0.01) {
      // Trailing silence: keep a short tail.
      pieces.push({ kind: "audio", from: cursor, to: Math.min(rawDuration, gap.start + 0.35) });
      cursor = rawDuration;
      continue;
    }
    if (gap.target === null || (!gap.sentence && length <= gap.target)) {
      continue;
    }
    const kept = Math.min(length, gap.target);
    pieces.push({ kind: "audio", from: cursor, to: gap.start + kept / 2 });
    // Skip silences that round to 0 ms: ffmpeg reads atrim=duration=0.000 as
    // "no limit" and writes silence forever (a 2.8 GB file once).
    if (gap.target - length >= 0.001) {
      pieces.push({ kind: "silence", duration: gap.target - length });
    }
    cursor = gap.end - kept / 2;
  }
  if (cursor < rawDuration) {
    pieces.push({ kind: "audio", from: cursor, to: rawDuration });
  }
} else {
  pieces.push({ kind: "audio", from: 0, to: rawDuration });
}

const probe = execFileSync(ffprobe, ["-v", "error", "-show_entries", "stream=sample_rate,channel_layout", "-of", "csv=p=0", sourcePath])
  .toString()
  .trim()
  .split(",");
const sampleRate = probe[0];
const channelLayout = probe[1] && probe[1] !== "unknown" ? probe[1] : "mono";
const filter =
  pieces
    .map((piece, i) =>
      piece.kind === "audio"
        ? `[0:a]atrim=start=${piece.from.toFixed(3)}:end=${piece.to.toFixed(3)},asetpts=PTS-STARTPTS[p${i}]`
        : `anullsrc=r=${sampleRate}:cl=${channelLayout},atrim=duration=${piece.duration.toFixed(3)},asetpts=PTS-STARTPTS[p${i}]`,
    )
    .join(";") + `;${pieces.map((_, i) => `[p${i}]`).join("")}concat=n=${pieces.length}:v=0:a=1[out]`;
execFileSync(ffmpeg, ["-y", "-loglevel", "error", "-i", sourcePath, "-filter_complex", filter, "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k", audioPath]);
if (sourcePath !== rawPath) {
  rmSync(sourcePath);
}

// Map an original time to the new timeline. Times inside a removed stretch map
// to the cut point; inserted silence pushes everything after it.
const remap = (t: number): number => {
  let output = 0;
  for (const piece of pieces) {
    if (piece.kind === "silence") {
      output += piece.duration;
      continue;
    }
    if (t <= piece.from) {
      return output;
    }
    if (t <= piece.to) {
      return output + (t - piece.from);
    }
    output += piece.to - piece.from;
  }
  return output;
};

const captions: Caption[] = words.map((w, index) => {
  const startMs = Math.round(remap(w.start) * 1000);
  const endMs = Math.round(remap(w.end) * 1000);
  return {
    text: index === 0 ? w.text : ` ${w.text}`,
    startMs,
    endMs,
    timestampMs: Math.round((startMs + endMs) / 2),
    confidence: null,
  };
});

// Put back the normal spelling of the words respelled with "sh" (same words, one for one).
if (SHORTS_SHEISMO) {
  if (captions.length === beforeSheismo.length) {
    captions.forEach((c, i) => {
      if (c.text.trim() !== beforeSheismo[i]) c.text = (i === 0 ? "" : " ") + beforeSheismo[i];
    });
  } else {
    console.warn(`Captions have ${captions.length} words and the text ${beforeSheismo.length}: "sh" spellings left as spoken.`);
  }
}

// Put back the written form of names in PRONUNCIATIONS (the voice heard the spoken one).
const bare = (w: string) => w.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
for (const [written, spoken] of PRONUNCIATIONS) {
  const from = spoken.split(/\s+/);
  const to = written.split(/\s+/);
  if (from.length !== to.length) continue;
  for (let i = 0; i + from.length <= captions.length; i++) {
    if (!from.every((w, k) => bare(captions[i + k].text.trim()) === w)) continue;
    from.forEach((w, k) => {
      const c = captions[i + k];
      c.text = c.text.replace(w, to[k]);
    });
  }
}

const finalDuration = Number(
  execFileSync(ffprobe, ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", audioPath]).toString().trim(),
);
console.log(`Audio: ${path.relative(process.cwd(), audioPath)}`);
console.log(
  `${captions.length} words, ${rawDuration.toFixed(1)} s raw -> ${finalDuration.toFixed(1)} s re-timed (${(captions.length / Math.max(finalDuration, 1)).toFixed(2)} words/s)`,
);

if (writeTranscript) {
  const transcriptPath = path.join(process.cwd(), "src", "transcripts", `${outName}.json`);
  writeFileSync(transcriptPath, JSON.stringify(captions, null, 2) + "\n");
  console.log(`Transcript: ${path.relative(process.cwd(), transcriptPath)}`);
}
