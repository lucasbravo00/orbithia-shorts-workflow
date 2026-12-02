import { AbsoluteFill } from "remotion";
import { SANS } from "../brand/fonts";
import { SAFE_ZONE, VIDEO } from "../brand/theme";

// Studio-only overlay that shades the areas covered by the YouTube Shorts UI.
// Turn it on with the `showSafeZones` prop of a composition; never render it in a final video.
export const SafeZoneGuide: React.FC = () => {
  const shade = "rgba(255, 40, 40, 0.28)";
  const label: React.CSSProperties = {
    position: "absolute",
    fontFamily: SANS,
    fontWeight: 900,
    fontSize: 26,
    color: "white",
    textShadow: "0 2px 4px black",
  };
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: SAFE_ZONE.top, backgroundColor: shade }} />
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: SAFE_ZONE.bottom, backgroundColor: shade }} />
      <div
        style={{
          position: "absolute",
          right: 0,
          top: SAFE_ZONE.top,
          width: SAFE_ZONE.right,
          height: VIDEO.height - SAFE_ZONE.top - SAFE_ZONE.bottom,
          backgroundColor: shade,
        }}
      />
      <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: SAFE_ZONE.left, backgroundColor: "rgba(255,40,40,0.12)" }} />
      <div style={{ ...label, left: 24, bottom: SAFE_ZONE.bottom - 40 }}>UI DE SHORTS: 20% INFERIOR</div>
      <div style={{ ...label, right: 12, top: SAFE_ZONE.top + 12, width: SAFE_ZONE.right - 12, textAlign: "right" }}>BOTONES</div>
    </AbsoluteFill>
  );
};
