interface TTSOptions {
  speed?: number;
  voice?: string | null;
}

class TTSService {
  private synth = window.speechSynthesis;
  private currentUtterance: SpeechSynthesisUtterance | null = null;

  async speak(text: string, options: TTSOptions = {}): Promise<void> {
    this.cancel();
    const cleanText = text.replace(/[\u{1F600}-\u{1F64F}\u{2728}\u{1F389}]/gu, '').trim();
    if (!cleanText) return;

    return new Promise((resolve, reject) => {
      const utterance = new SpeechSynthesisUtterance(cleanText);
      utterance.lang = 'en-US';
      utterance.rate = options.speed ?? 0.9;

      const voices = this.synth.getVoices().filter(v => v.lang.startsWith('en'));
      if (options.voice) {
        const match = voices.find(v => v.voiceURI === options.voice);
        if (match) utterance.voice = match;
      } else if (voices.length > 0) {
        const preferred = voices.find(v =>
          v.name.includes('Samantha') || v.name.includes('Google') || v.name.includes('Female')
        );
        if (preferred) utterance.voice = preferred;
        else utterance.voice = voices[0];
      }

      utterance.onend = () => {
        this.currentUtterance = null;
        resolve();
      };
      utterance.onerror = (e) => {
        this.currentUtterance = null;
        if (e.error !== 'canceled') reject(e);
        else resolve();
      };

      this.currentUtterance = utterance;
      this.synth.speak(utterance);
    });
  }

  cancel(): void {
    if (this.currentUtterance) {
      this.synth.cancel();
      this.currentUtterance = null;
    }
  }

  getVoices(): SpeechSynthesisVoice[] {
    return this.synth.getVoices().filter(v => v.lang.startsWith('en'));
  }
}

export const ttsService = new TTSService();
