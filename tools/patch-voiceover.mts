// Re-records only the end of a narration (from a phrase to the last word) and
// splices it into the finished take, keeping every earlier word and timestamp.
// Use it to fix a mispronounced word near the end without changing the rest.
//
//   1. Generate takes:  node --env-file-if-exists=.env tools/patch-voiceover.mts short-04 --from "Y mañana" --takes 4
//      -> audio/short-04.patch-1.mp3 (+ .alignment.json), patch-2, ...
//      The voice gets the previous text (and, with --loop, the first sentence as the
//      next text) so the new piece keeps the same intonation.
//   2. Splice one:      node --env-file-if-exists=.env tools/patch-voiceover.mts short-04 --from "Y mañana" --use 2
//      -> audio/short-04.mp3 and src/transcripts/short-04.json are rewritten
//         (the previous versions are kept as *.before-patch.*).
//
// Optional: --text "..." replaces the patched words (default: the script's own words);
// --first K numbers new takes from K, to keep earlier ones.
import { execFileSync } from "node:child_process";
import { copyFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import type { Caption } from "@remotion/captions";
import { LANGUAGE_CODE, MODEL_ID, PRONUNCIATIONS, SENTENCE_PAUSE_S, SPOKEN_REPLACEMENTS, VOICE_ID, VOICE_SETTINGS } from "./voice-config.mts";

type Alignment = { characters: string[]; character_start_times_seconds: number[]; character_end_times_seconds: number[] };

const args = process.argv.slice(2);
const flag = (name: string): string | undefined => {
  const index = args.indexOf(name);
  return index >= 0 ? args[index + 1] : undefined;
};
const slug = args[0];
const from = flag("--from");
if (!slug || slug.startsWith("--") || !from) {
  console.error('Usage: tools/patch-voiceover.mts short-NN --from "first words" [--takes N | --use N] [--text "..."] [--loop]');
  process.exit(1);
}

const normalize = (w: string) =>
  w
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9ñ]/g, "");

const root = process.cwd();
const ffmpeg = path.join(root, "tools", "bin", "ffmpeg");
const ffprobe = path.join(root, "tools", "bin", "ffprobe");
const audioPath = path.join(root, "audio", `${slug}.mp3`);
const transcriptPath = path.join(root, "src", "transcripts", `${slug}.json`);
const scriptPath = path.join(root, "scripts", `${slug}.md`);

const recording = (() => {
  const lines = readFileSync(scriptPath, "utf8").split("\n");
  const section = lines.findIndex((l) => /^##\s+Texto para grabar/i.test(l));
  const line = lines.slice(section >= 0 ? section + 1 : 0).find((l) => l.startsWith("> "));
  if (!line) throw new Error(`No recording text in ${scriptPath}`);
  return line.slice(2).trim();
})();
const spoken = (text: string) => [...SPOKEN_REPLACEMENTS, ...PRONUNCIATIONS].reduce((t, [a, b]) => t.split(a).join(b), text);

// Where the patch starts, in the script text and in the transcript.
const fromAt = recording.indexOf(from);
if (fromAt < 0) throw new Error(`"${from}" is not in the recording text`);
const previousText = spoken(recording.slice(Math.max(0, fromAt - 600), fromAt).trim());
const patchText = spoken(flag("--text") ?? recording.slice(fromAt).trim());
const firstSentence = recording.split(/(?<=[.?!])\s+/)[0];

// A second splice starts again from the untouched narration, if it was kept.
const backupAudio = audioPath.replace(/\.mp3$/, ".before-patch.mp3");
const backupTranscript = transcriptPath.replace(/\.json$/, ".before-patch.json");
const sourceAudio = existsSync(backupAudio) ? backupAudio : audioPath;
const captions = JSON.parse(readFileSync(existsSync(backupTranscript) ? backupTranscript : transcriptPath, "utf8")) as Caption[];
const target = from.split(/\s+/).map(normalize);
const fromIndex = captions.findIndex((_, i) => target.every((w, k) => normalize(captions[i + k]?.text ?? "") === w));
if (fromIndex <= 0) throw new Error(`"${from}" is not in ${transcriptPath}`);

const takePath = (n: number) => path.join(root, "audio", `${slug}.patch-${n}.mp3`);
const takeAlignment = (n: number) => path.join(root, "audio", `${slug}.patch-${n}.alignment.json`);

const words = (al: Alignment) => {
  const out: { text: string; start: number; end: number }[] = [];
  let cur = "";
  let s = 0;
  let e = 0;
  al.characters.forEach((c, i) => {
    if (/\s/.test(c)) {
      if (cur) out.push({ text: cur, start: s, end: e });
      cur = "";
      return;
    }
    if (!cur) s = al.character_start_times_seconds[i];
    cur += c;
    e = al.character_end_times_seconds[i];
  });
  if (cur) out.push({ text: cur, start: s, end: e });
  return out;
};

const takes = flag("--takes");
const use = flag("--use");

if (takes) {
  const apiKey = process.env.ELEVENLABS_API_KEY;
  if (!apiKey) {
    console.error("Missing ELEVENLABS_API_KEY in .env");
    process.exit(1);
  }
  const first = Number(flag("--first") ?? 1);
  for (let n = first; n < first + Number(takes); n++) {
    const response = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${VOICE_ID}/with-timestamps`, {
      method: "POST",
      headers: { "xi-api-key": apiKey, "Content-Type": "application/json" },
      body: JSON.stringify({
        text: patchText,
        model_id: MODEL_ID,
        language_code: LANGUAGE_CODE,
        voice_settings: VOICE_SETTINGS,
        previous_text: previousText,
        ...(args.includes("--loop") ? { next_text: spoken(firstSentence) } : {}),
      }),
    });
    if (!response.ok) {
      console.error(`ElevenLabs error ${response.status}: ${await response.text()}`);
      process.exit(1);
    }
    const result = (await response.json()) as { audio_base64: string; alignment: Alignment };
    writeFileSync(takePath(n), Buffer.from(result.audio_base64, "base64"));
    writeFileSync(takeAlignment(n), JSON.stringify({ text: patchText, alignment: result.alignment }) + "\n");
    console.log(`Take ${n}: ${path.relative(root, takePath(n))}`);
  }
  process.exit(0);
}

if (!use) {
  console.error("Pass --takes N to generate takes or --use N to splice one.");
  process.exit(1);
}

// ---- splice take `use` into the finished narration
const n = Number(use);
const al = (JSON.parse(readFileSync(takeAlignment(n), "utf8")) as { alignment: Alignment }).alignment;
const patchWords = words(al);
const patchDuration = Number(execFileSync(ffprobe, ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", takePath(n)]).toString().trim());

// Cut the old take in the middle of the pause before the patched words, so the
// pause stays SENTENCE_PAUSE_S long (half from the old take, half from the new).
const half = (SENTENCE_PAUSE_S ?? 0.6) / 2;
const prevEnd = captions[fromIndex - 1].endMs / 1000;
const nextStart = captions[fromIndex].startMs / 1000;
const silences = (file: string) => {
  const log = execFileSync("sh", ["-c", `"${ffmpeg}" -hide_banner -i "${file}" -af silencedetect=noise=-40dB:d=0.06 -f null - 2>&1`]).toString();
  const s = [...log.matchAll(/silence_start: ([\d.]+)/g)].map((m) => Number(m[1]));
  const e = [...log.matchAll(/silence_end: ([\d.]+)/g)].map((m) => Number(m[1]));
  return s.map((start, i) => ({ start, end: e[i] ?? Infinity }));
};
const gap = silences(sourceAudio)
  .filter((g) => g.end > prevEnd - 0.4 && g.start < nextStart + 0.1)
  .sort((a, b) => b.end - b.start - (a.end - a.start))[0];
const cut = gap ? Math.min(gap.start + half, (gap.start + gap.end) / 2) : (prevEnd + nextStart) / 2;
// Leading and trailing silence of the new take.
const takeSilences = silences(takePath(n));
const lead = takeSilences[0] && takeSilences[0].start <= 0.01 ? takeSilences[0].end : 0;
const startIn = Math.max(0, lead - half);
// If the take starts with less than half a pause, pad it with silence.
const pad = Math.max(0, half - lead);
// The speech ends where the take's final silence starts (the alignment stretches the last word).
const tail = takeSilences.find((g) => g.end >= patchDuration - 0.1 && g.start > lead + 0.2);
const speechEnd = tail ? tail.start : patchWords[patchWords.length - 1].end;
const endIn = Math.min(patchDuration, speechEnd + 0.35);

// Keep the untouched narration as *.before-patch.* (only the first time).
if (!existsSync(backupAudio)) copyFileSync(audioPath, backupAudio);
if (!existsSync(backupTranscript)) copyFileSync(transcriptPath, backupTranscript);
const tmp = audioPath.replace(/\.mp3$/, ".splice.wav");
execFileSync(ffmpeg, [
  "-y",
  "-loglevel",
  "error",
  "-i",
  backupAudio,
  "-i",
  takePath(n),
  "-filter_complex",
  `[0:a]atrim=end=${cut.toFixed(3)},asetpts=PTS-STARTPTS,aformat=sample_rates=44100:channel_layouts=mono[a];` +
    `anullsrc=r=44100:cl=mono,atrim=duration=${Math.max(0.001, pad).toFixed(3)},asetpts=PTS-STARTPTS[p];` +
    `[1:a]atrim=start=${startIn.toFixed(3)}:end=${endIn.toFixed(3)},asetpts=PTS-STARTPTS,aformat=sample_rates=44100:channel_layouts=mono[b];[a][p][b]concat=n=3:v=0:a=1[out]`,
  "-map",
  "[out]",
  tmp,
]);
execFileSync(ffmpeg, ["-y", "-loglevel", "error", "-i", tmp, "-c:a", "libmp3lame", "-b:a", "192k", audioPath]);
execFileSync("rm", [tmp]);

const offset = cut + pad - startIn;
const kept = captions.slice(0, fromIndex);
const added: Caption[] = patchWords.map((w) => {
  const end = Math.min(w.end, speechEnd);
  return {
    text: ` ${w.text}`,
    startMs: Math.round((w.start + offset) * 1000),
    endMs: Math.round((end + offset) * 1000),
    timestampMs: Math.round(((w.start + end) / 2 + offset) * 1000),
    confidence: null,
  };
});
writeFileSync(transcriptPath, JSON.stringify([...kept, ...added], null, 2) + "\n");
console.log(`Spliced take ${n} at ${cut.toFixed(2)} s. ${kept.length} words kept, ${added.length} new.`);
console.log(`Audio: ${path.relative(root, audioPath)}  Transcript: ${path.relative(root, transcriptPath)}`);
