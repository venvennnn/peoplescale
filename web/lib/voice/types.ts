export interface STT {
  start(lang: string, onPartial: (text: string) => void): Promise<string>;
  stop(): void;
}

export interface TTS {
  speak(text: string, lang: string): Promise<void>;
}
