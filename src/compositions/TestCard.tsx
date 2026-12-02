import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

// Minimal 3-second composition used to verify that rendering works.
export const TestCard: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#0E1A2B",
        justifyContent: "center",
        alignItems: "center",
      }}
    >
      <div
        style={{
          color: "#C9A45C",
          fontFamily: "Georgia, serif",
          fontSize: 120,
          opacity: interpolate(frame, [0, 1 * fps], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
          scale: interpolate(frame, [0, 3 * fps], [0.9, 1.05]),
        }}
      >
        Orbithia
      </div>
    </AbsoluteFill>
  );
};
