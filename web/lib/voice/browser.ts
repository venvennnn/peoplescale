import type { STT, TTS } from "./types";

type SpeechResultEvent = {
  resultIndex: number;
  results: ArrayLike<{ isFinal: boolean; 0?: { transcript: string } }>;
};

type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: SpeechResultEvent) => void) | null;
  onerror: ((event: { error?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
};

function recognitionCtor(): (new () => Recognition) | null {
  if (typeof window === "undefined") return null;
  const w = window as Window & {
    SpeechRecognition?: new () => Recognition;
    webkitSpeechRecognition?: new () => Recognition;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

export class BrowserSTT implements STT {
  private rec: Recognition | null = null;

  start(lang: string, onPartial: (text: string) => void): Promise<string> {
    const Ctor = recognitionCtor();
    if (!Ctor) return Promise.reject(new Error("Web Speech API is not available"));
    return new Promise((resolve, reject) => {
      const rec = new Ctor();
      this.rec = rec;
      rec.lang = lang;
      rec.interimResults = true;
      rec.continuous = true;
      let finalText = "";
      let settled = false;
      const finish = (text: string) => {
        if (settled) return;
        settled = true;
        resolve(text.trim());
      };
      rec.onresult = (event) => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const bit = event.results[i][0]?.transcript || "";
          if (event.results[i].isFinal) finalText += `${bit} `;
          else interim += bit;
        }
        onPartial((finalText + interim).trim());
      };
      rec.onerror = (event) => {
        if (event.error === "aborted" || event.error === "no-speech") finish(finalText);
        else reject(new Error(event.error || "speech recognition failed"));
      };
      rec.onend = () => finish(finalText);
      try {
        rec.start();
      } catch (error) {
        reject(error instanceof Error ? error : new Error("could not start recognition"));
      }
    });
  }

  stop() {
    try {
      this.rec?.stop();
    } catch {
      /* already stopped */
    }
  }
}

export class BrowserTTS implements TTS {
  async speak(text: string, lang: string): Promise<void> {
    if (typeof window === "undefined" || !window.speechSynthesis) return;
    const synth = window.speechSynthesis;
    await new Promise<void>((resolve) => {
      let done = false;
      let poll = 0;
      let cap = 0;
      const finish = () => {
        if (done) return;
        done = true;
        window.clearInterval(poll);
        window.clearTimeout(cap);
        resolve();
      };
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = lang;
      const pick = () => {
        const voices = synth.getVoices();
        const voice =
          voices.find((item) => item.lang === lang) ||
          voices.find((item) => item.lang.toLowerCase().startsWith(lang.slice(0, 2).toLowerCase()));
        if (voice) utterance.voice = voice;
      };
      pick();
      utterance.onend = finish;
      utterance.onerror = finish;
      synth.cancel();
      synth.speak(utterance);
      const startedAt = performance.now();
      let started = false;
      poll = window.setInterval(() => {
        if (synth.speaking) started = true;
        else if (started || performance.now() - startedAt > 700) finish();
      }, 150);
      cap = window.setTimeout(finish, Math.min(8000, 700 + text.length * 40));
    });
  }
}

export function browserSpeechAvailable(): boolean {
  return recognitionCtor() !== null;
}
