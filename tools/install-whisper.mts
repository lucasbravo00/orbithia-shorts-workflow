// Installs Whisper.cpp and the multilingual model into ./whisper.cpp
// Usage: npm run whisper:install
import {
  downloadWhisperModel,
  installWhisperCpp,
} from "@remotion/install-whisper-cpp";
import {
  WHISPER_CPP_VERSION,
  WHISPER_MODEL,
  WHISPER_PATH,
} from "./whisper-config.mts";

await installWhisperCpp({
  to: WHISPER_PATH,
  version: WHISPER_CPP_VERSION,
});

await downloadWhisperModel({
  model: WHISPER_MODEL,
  folder: WHISPER_PATH,
});

console.log(
  `Whisper.cpp ${WHISPER_CPP_VERSION} and model "${WHISPER_MODEL}" ready in ${WHISPER_PATH}`,
);
