// Renders many stills of a composition with one bundle and one browser, and
// joins them into a contact sheet. For reviewing a video without rendering it.
//
// Usage: node tools/render-stills.mts <CompositionId> <outDir> <seconds,comma,separated> [scale]
import { execFileSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { openBrowser, renderStill, selectComposition } from "@remotion/renderer";

const [compositionId, outDir, secondsArg, scaleArg] = process.argv.slice(2);
if (!compositionId || !outDir || !secondsArg) {
  console.error("Usage: node tools/render-stills.mts <CompositionId> <outDir> <s1,s2,...> [scale]");
  process.exit(1);
}
const scale = Number(scaleArg ?? "0.33");
mkdirSync(outDir, { recursive: true });

const serveUrl = await bundle({ entryPoint: path.join(process.cwd(), "src", "index.ts") });
const browser = await openBrowser("chrome", { chromeMode: "chrome-for-testing" });
const composition = await selectComposition({ serveUrl, id: compositionId, puppeteerInstance: browser, chromeMode: "chrome-for-testing" });

const files: string[] = [];
for (const seconds of secondsArg.split(",").map(Number)) {
  const frame = Math.min(composition.durationInFrames - 1, Math.round(seconds * composition.fps));
  const output = path.join(outDir, `t${seconds.toFixed(2).padStart(7, "0")}.png`);
  await renderStill({ serveUrl, composition, frame, output, scale, puppeteerInstance: browser, chromeMode: "chrome-for-testing" });
  files.push(output);
  console.log(`${seconds}s -> ${path.basename(output)}`);
}
await browser.close({ silent: true });

// Contact sheet with timestamps (uses Python Pillow, available on this machine).
execFileSync("python3", [
  "-I",
  "-c",
  `
import sys
from PIL import Image, ImageDraw
files=sys.argv[1:-1]; out=sys.argv[-1]
ims=[Image.open(f) for f in files]
w,h=ims[0].size; cols=min(8,len(ims)); rows=(len(ims)+cols-1)//cols
s=Image.new('RGB',(cols*(w+6),rows*(h+22)),'white'); d=ImageDraw.Draw(s)
for i,(f,im) in enumerate(zip(files,ims)):
    x=(i%cols)*(w+6); y=(i//cols)*(h+22)
    s.paste(im,(x,y+22)); d.text((x+4,y+4),f.split('/')[-1][1:-4]+'s',fill='black')
s.save(out)
`,
  ...files,
  path.join(outDir, "sheet.png"),
]);
console.log(`Sheet: ${path.join(outDir, "sheet.png")}`);
