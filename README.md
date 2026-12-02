# Orbithia Shorts workflow

A workflow for vertical YouTube Shorts (1080x1920, 30 fps) where:

- **Blender** renders every scene from Python scripts (stage lighting, haze, depth of field, motion blur),
- **ElevenLabs** narrates the script with a voice clone and returns word-level timestamps,
- **Remotion** lays the Blender frames, word-by-word painted subtitles, overlays, voice and music into the final video.

It is the production pipeline of the Orbithia channel, without the channel's scripts or finished shorts. A small
example (`Example` composition) runs the whole chain.

```
scripts/short-NN.md ──> npm run voiceover ──> audio/short-NN.mp3
                                          └─> src/transcripts/short-NN.json (word timings)
                                                      │
tools/blender/<scenes>.py ──> out/blender/<short>/anim/<scene>/####.jpg
                                                      │
src/shorts/<short>/ (Remotion) ──> frames + subtitles + overlays + voice + music ──> out/short-NN.mp4
```

## Requirements

- Node 22.18 or newer (the tools are TypeScript run directly by Node).
- [Blender](https://www.blender.org/) 5.x on the PATH as `blender` (`brew install --cask blender` on macOS).
- An [ElevenLabs](https://elevenlabs.io/) API key and a voice ID, for the narration.
- Python 3 with Pillow, for contact sheets (`tools/blender/contact_sheet.py`).
- Optional, for realistic people: [MPFB](https://extensions.blender.org/add-ons/mpfb/) (MakeHuman Plugin For Blender,
  GPL-3.0) installed with `blender --online-mode -c extension install -s -e mpfb`, plus the MakeHuman system assets
  (CC0) in MPFB's user data folder. See `tools/blender/orbithia3d/realhuman.py` and `cast.py`.
- Optional: Whisper.cpp (`npm run whisper:install`) to transcribe your own recordings instead of using ElevenLabs.

The tools were built on macOS (Apple Silicon): `tools/bin/ffmpeg` wraps Remotion's bundled ffmpeg for darwin-arm64,
Cycles uses Metal, and Remotion renders with Chrome for Testing. Other platforms need small changes there.

## Setup

```bash
npm install
cp .env.example .env   # then fill in ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID
npm run dev            # Remotion Studio
```

## Try the example

```bash
npm run blender -- tools/blender/example_scene.py -- --scene wide --scale 25 --samples 4
npm run blender -- tools/blender/example_scene.py -- --scene close --scale 25 --samples 4
npx remotion render Example out/example.mp4
```

At `--scale 25` each scene takes about a minute. Drop the flags for full quality (EEVEE, 32 samples, 1080x1920).

## Making a short

1. **Script.** Copy `scripts/short-template.md` to `scripts/short-NN.md`. The narration goes on one `> ` line under
   `## Texto para grabar`. Write the art concept (what each look and light means, characters, sets, camera) in the
   same file.
2. **Narration.** `npm run voiceover -- short-NN` writes `audio/short-NN.mp3` and `src/transcripts/short-NN.json`.
   Every pause after a sentence is retimed to 0.6 s. `--sentences 3` makes a cheap preview; `--reuse` retimes the
   last take without calling the API. Fix a misread word with `PRONUNCIATIONS` or `SPOKEN_REPLACEMENTS` in
   `tools/voice-config.mts`, and re-record only the end of a take with `npm run patch-voiceover`.
3. **Look test.** Build the sets and characters with `tools/blender/orbithia3d/` and render 4 to 6 key stills
   (`--still`) before animating anything. `tools/blender/lookdev_characters.py` shows the stylized people in five
   surface styles.
4. **Scenes.** Write `src/shorts/shortNN/scenes.json` (name, start and end frame of each scene; overlapping ranges
   cross-dissolve) and one Blender builder per scene, timed to the voice with `anim.word_time()`. Copy
   `tools/blender/example_scene.py` as a start.
5. **Render the frames** in the background, one scene per run (an interrupted run resumes where it stopped).
6. **Composition.** Copy `src/shorts/example/` and register it in `src/Root.tsx`. Land overlays on spoken words
   with `findWordFrame()` (`src/lib/timing.ts`), never with estimated times.
7. **Stills.** `npm run stills -- ShortNN out/stills 1,4.5,9 0.33` renders a contact sheet of any seconds, to review
   every beat before the full render.
8. **Music.** An instrumental track whose license allows YouTube use, about 17 to 18 dB under the voice (the voice's
   speech median against the music in the voice's pauses), started on a downbeat after any silence in the track.
9. **Render.** `npx remotion render ShortNN out/short-NN.mp4`.
10. **QA.** Check the duration, measure every text overlay frame by frame for flicker, compare the last frame with
    frame 0 (the shorts loop), and measure the music level.

## Layout

| Path | What it holds |
|---|---|
| `src/brand/` | Format, colors, safe zones (`theme.ts`), fonts and the font gate that holds the render until fonts load. |
| `src/components/` | `PaintedSubtitles` (the narration painted word by word), `Overlays` (labels, archive cards, bubbles, counters, comment box), `SafeZoneGuide`. |
| `src/lib/` | Word timing (`findWordFrame`) and Spanish text helpers. |
| `src/shorts/example/` | The example composition: Blender frames, cross-dissolves, subtitles, an archive card, optional voice and music. |
| `tools/generate-voiceover.mts` | ElevenLabs narration with word timestamps and sentence-pause retiming. |
| `tools/patch-voiceover.mts` | Re-records the end of a take and splices it in. |
| `tools/sheismo.mts` | Optional Rioplatense ll and y ("sh") respelling for the voice, subtitles unchanged. |
| `tools/render-stills.mts` | Stills of any composition at any seconds, joined in a contact sheet. |
| `tools/blender/orbithia3d/` | The Blender kit: `scene` (render settings, camera, bloom), `stage` (theater stage with a key spot, beam and haze), `props` (materials, 3D text, lights), `shapes`, `materials`, `people` (stylized people), `anim` (eased keys in seconds), and for MPFB people `realhuman`, `cast` and `acting` (hand-keyed gestures solved with IK and springs). |

## Lessons built into the defaults

- Shorts safe zones: nothing important in the bottom 20% or under the right button column; subtitles sit around
  y 1340, so the prop that carries a beat goes above them.
- Remotion renders with one browser tab (`remotion.config.ts`): with several tabs, HTML overlays vanished from some
  frames.
- Blender frames are JPEG at quality 95: PNG sequences filled the disk.
- EEVEE at 32 samples looks the same as 96 for these scenes, at about a third of the time.
- Never let two visible faces share a plane (z-fighting flickers); rest objects a few millimeters proud.
- Bake metaballs to meshes (`shapes.bake_metaball`): a live metaball shimmers when it moves.
- Motion is eased and continuous, with motion blur: no stiff cuts between still poses, no camera shake, and a
  camera that turns about 180 degrees orbits its subject over 1.5 s or more.
- Anything keyed to switch on at a scene's start is keyed before it, so frame 0 matches the last frame of a loop.
- Long renders need the computer awake: on macOS check `pmset -g custom` and run `caffeinate -i -w <pid>`.

## Third-party notes

- [Remotion](https://www.remotion.dev/) has its own license: free for individuals and small companies, a company
  license otherwise. See remotion.dev/license.
- MPFB is GPL-3.0 and is installed separately as a Blender extension; this repo only calls it.
- `skills-lock.json` pins the official Remotion agent skills (github.com/remotion-dev/skills) used with Claude Code.
