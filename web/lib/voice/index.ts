import { api } from "../api";
import { BrowserSTT, BrowserTTS } from "./browser";
import { SarvamSTT, SarvamTTS } from "./sarvam";
import type { STT, TTS } from "./types";

export type VoiceStack = {
  stt: STT;
  tts: TTS;
  provider: "sarvam" | "browser";
};

export async function createVoice(): Promise<VoiceStack> {
  try {
    const health = await api.health();
    if (health.stt === "sarvam") {
      return { stt: new SarvamSTT(), tts: new SarvamTTS(), provider: "sarvam" };
    }
  } catch {
    /* fall through to the browser */
  }
  return { stt: new BrowserSTT(), tts: new BrowserTTS(), provider: "browser" };
}

export async function openAnalyser(): Promise<{
  analyser: AnalyserNode;
  close: () => void;
} | null> {
  if (!navigator.mediaDevices?.getUserMedia) return null;
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const context = new AudioContext();
  const source = context.createMediaStreamSource(stream);
  const analyser = context.createAnalyser();
  analyser.fftSize = 1024;
  source.connect(analyser);
  return {
    analyser,
    close: () => {
      stream.getTracks().forEach((track) => track.stop());
      context.close().catch(() => undefined);
    },
  };
}

export function watchSilence(analyser: AnalyserNode, onSilence: () => void): () => void {
  const data = new Uint8Array(analyser.fftSize);
  const started = performance.now();
  let heard = false;
  let silentSince: number | null = null;
  let frame = 0;
  const tick = () => {
    analyser.getByteTimeDomainData(data);
    let sum = 0;
    for (const value of data) {
      const x = (value - 128) / 128;
      sum += x * x;
    }
    const rms = Math.sqrt(sum / data.length);
    const now = performance.now();
    if (rms > 0.025) {
      heard = true;
      silentSince = null;
    } else if (heard) {
      silentSince = silentSince ?? now;
      if (now - silentSince > 1200) {
        onSilence();
        return;
      }
    }
    if (now - started > 20000) {
      onSilence();
      return;
    }
    frame = requestAnimationFrame(tick);
  };
  frame = requestAnimationFrame(tick);
  return () => cancelAnimationFrame(frame);
}
