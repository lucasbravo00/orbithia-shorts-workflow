# Shorts workflow: notes for Claude

Read `README.md` first: it describes the pipeline (script, narration, Blender scenes, Remotion composition, QA).

## Rules

- Code, file names, comments and commits are in English. Scripts, subtitles and on-screen text are in Spanish.
- Never use the em dash in any text. Use a colon, parentheses or a period.
- Do not invent data, quotes or studies. Every fact in a script has a verified source written in the script file.
- Show the script and the art concept for approval before producing anything. Then a look test of 4 to 6 stills.
- Time every visual from the real voice timings (`findWordFrame()` in Remotion, `anim.word_time()` in Blender),
  never from script estimates.
- 3D in Remotion is driven by `useCurrentFrame()`, never `useFrame`.

## Quality bar (check before showing anything)

- Review stills at every beat (`npm run stills`) and fix them until each shot reads at a glance: one idea per shot,
  the subject whole and placed on purpose, nothing important under the subtitles (around y 1340) or in the bottom
  20%, no overlay colliding with a 3D element.
- Physically believable: nothing passes through anything, no camera shake, no z-fighting, nothing upside down.
- Small motions are smooth: a buzzing phone gets vibration marks and a glow, never a position jitter.
- After the render, measure each text overlay frame by frame (crop it with ffmpeg and count dark pixels per frame);
  a frame well below both neighbors is a flicker. Compare the last frame with frame 0.
- Music: no 50 ms window under -50 dB in the final mix, and the music about 17 to 18 dB under the voice. A
  music-only fix needs no full render: render the audio (`npx remotion render ShortNN file.wav --codec=wav`) and
  remux it with ffmpeg (`-c:v copy`).
- Fix what you find before delivering. Do not hand over a list of known bugs.

## Blender

- Scenes are Python scripts run headless: `npm run blender -- tools/blender/<script>.py -- <args>`.
- Frames go to `out/blender/<short>/anim/<scene>/####.jpg` (JPEG 95), read by Remotion through `public/blender`.
- Check per-frame render times early (EEVEE at 32 samples: about 7 to 15 s per full frame without hair) and keep the
  machine awake for long renders.
- For MPFB people: keep gestures below the chest, never turn the head more than about 75 degrees off the chest's
  forward, keep the two hands about 26 cm apart, and route a hand moving near the body through a waypoint so it
  does not sweep across the face.
