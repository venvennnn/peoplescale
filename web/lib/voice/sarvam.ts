import type { STT, TTS } from "./types";

export class SarvamSTT implements STT {
  private recorder: MediaRecorder | null = null;

  start(lang: string, onPartial: (text: string) => void): Promise<string> {
    return new Promise((resolve, reject) => {
      navigator.mediaDevices
        .getUserMedia({ audio: true })
        .then((stream) => {
          const recorder = new MediaRecorder(stream);
          const chunks: Blob[] = [];
          this.recorder = recorder;
          recorder.ondataavailable = (event) => {
            if (event.data.size) chunks.push(event.data);
          };
          recorder.onstop = async () => {
            stream.getTracks().forEach((track) => track.stop());
            const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
            const body = new FormData();
            body.append("file", blob, "answer.webm");
            body.append("language", lang);
            try {
              const response = await fetch("/api/voice/stt", { method: "POST", body });
              if (!response.ok) throw new Error("Sarvam STT failed");
              const json = (await response.json()) as { transcript: string };
              onPartial(json.transcript || "");
              resolve((json.transcript || "").trim());
            } catch (error) {
              reject(error instanceof Error ? error : new Error("Sarvam STT failed"));
            }
          };
          recorder.start();
        })
        .catch((error) => reject(error instanceof Error ? error : new Error("microphone unavailable")));
    });
  }

  stop() {
    if (this.recorder && this.recorder.state !== "inactive") this.recorder.stop();
  }
}

export class SarvamTTS implements TTS {
  async speak(text: string, lang: string): Promise<void> {
    const response = await fetch("/api/voice/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language: lang }),
    });
    if (!response.ok) throw new Error("Sarvam TTS failed");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    await new Promise<void>((resolve, reject) => {
      const audio = new Audio(url);
      audio.onended = () => {
        URL.revokeObjectURL(url);
        resolve();
      };
      audio.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error("could not play audio"));
      };
      audio.play().catch(reject);
    });
  }
}
