/**
 * Note: When using the Node.JS APIs, the config file
 * doesn't apply. Instead, pass options directly to the APIs.
 *
 * All configuration options: https://remotion.dev/docs/config
 */

import { Config } from "@remotion/cli/config";

Config.setRspack(true);
Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
Config.setDefaultPremountInSeconds(2);

// The default Chrome Headless Shell crashes on macOS 26 (its GPU process cannot
// load ICU data). Chrome for Testing renders correctly on this machine.
Config.setChromeMode("chrome-for-testing");

// Render with a single browser tab. With several tabs drawing WebGL at the same
// time, some HTML overlays (labels, speech bubbles) vanished in the frames of
// some tabs. One tab renders every frame correctly; 3D is GPU-bound anyway.
Config.setConcurrency(1);
