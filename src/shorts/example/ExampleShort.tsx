// Example of the Blender + Remotion pipeline. The image is rendered in Blender (tools/blender/example_scene.py)
// as JPEG sequences under out/blender/example/anim/<scene>/, numbered by global frame and read through the
// public/blender symlink. Scenes that overlap in scenes.json are cross-dissolved. Remotion lays the subtitles,
// overlays, voice and music over it.
//
// Copy this folder for a new short: src/shorts/shortNN/ with its own scenes.json, transcript and Blender script.
import type { Caption } from "@remotion/captions";
import { Audio } from "@remotion/media";
import type React from "react";
import { useMemo } from "react";
import { AbsoluteFill, Img, getStaticFiles, interpolate, staticFile, useCurrentFrame } from "remotion";
import { FontGate } from "../../brand/FontGate";
import { COLORS } from "../../brand/theme";
import { ArchiveCard } from "../../components/Overlays";
import { PaintedSubtitles } from "../../components/PaintedSubtitles";
import { findWordFrame } from "../../lib/timing";
import transcript from "../../transcripts/example.json";
import scenes from "./scenes.json";

const captions = transcript as Caption[];
const FPS = 30;
const SCENES = scenes as Array<{ name: string; start: number; end: number }>;

// The narration (src/transcripts/example.json) lasts about 8.4 s; the last shot holds a moment longer.
export const EXAMPLE_FRAMES = 270;

// Narration and music are optional here, so the example renders without them. For a real short:
// voice from `npm run voiceover -- short-NN`, music about 17 to 18 dB under the voice, started on a downbeat.
const VOICE = "audio/example.mp3";
const MUSIC = { src: "audio/music-example.mp3", volume: 0.05, start: 0 };

const framePath = (name: string, frame: number): string => `blender/example/anim/${name}/${String(frame).padStart(4, "0")}.jpg`;

// One Blender frame, or a placeholder until the scene is rendered.
const Frame: React.FC<{ name: string; frame: number; files: Set<string>; opacity?: number }> = ({
  name,
  frame,
  files,
  opacity = 1,
}) => {
  const style = { position: "absolute", width: 1080, height: 1920, opacity } as const;
  const path = framePath(name, frame);
  if (!files.has(path)) {
    return (
      <AbsoluteFill style={{ ...style, backgroundColor: COLORS.nightSoft, justifyContent: "center", alignItems: "center" }}>
        <div style={{ color: COLORS.cream, fontFamily: "monospace", fontSize: 34 }}>{`Render ${path}`}</div>
      </AbsoluteFill>
    );
  }
  return <Img src={staticFile(path)} style={style} />;
};

// The frame's scene, or two scenes cross-dissolving where their ranges overlap.
const Frames: React.FC<{ frame: number; files: Set<string> }> = ({ frame, files }) => {
  const live = SCENES.filter((s) => frame >= s.start && frame < s.end);
  if (live.length === 0) {
    const last = SCENES[SCENES.length - 1];
    return <Frame name={last.name} frame={last.end - 1} files={files} />;
  }
  const [a, b] = live;
  return (
    <>
      <Frame name={a.name} frame={frame} files={files} />
      {b ? (
        <Frame
          name={b.name}
          frame={frame}
          files={files}
          opacity={interpolate(frame, [b.start, a.end - 1], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: (t) => t * t * (3 - 2 * t),
          })}
        />
      ) : null}
    </>
  );
};

const w = (phrase: string, occurrence = 1) => findWordFrame(captions, phrase, FPS, occurrence);

export const ExampleShort: React.FC = () => {
  const frame = useCurrentFrame();
  const files = useMemo(() => new Set(getStaticFiles().map((f) => f.name)), []);
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <Frames frame={Math.min(frame, EXAMPLE_FRAMES - 1)} files={files} />
      <ArchiveCard lines={["BLENDER + REMOTION", "Imagen en Blender", "Subtítulos y audio en Remotion"]} at={w("blender")} until={w("cuando") - 4} />
      <PaintedSubtitles captions={captions} />
      <FontGate />
      {files.has(VOICE) ? <Audio src={staticFile(VOICE)} /> : null}
      {files.has(MUSIC.src) ? (
        <Audio src={staticFile(MUSIC.src)} trimBefore={Math.round(MUSIC.start * FPS)} volume={MUSIC.volume} />
      ) : null}
    </AbsoluteFill>
  );
};
