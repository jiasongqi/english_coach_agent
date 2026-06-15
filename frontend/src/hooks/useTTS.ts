import { useCallback, useEffect, useRef } from 'react';
import { ttsService } from '@/services/ttsService';
import { useSettingsStore } from '@/stores/useSettingsStore';

export function useTTS() {
  const { ttsEnabled, ttsSpeed, ttsVoice } = useSettingsStore();
  const isEnabledRef = useRef(ttsEnabled);
  isEnabledRef.current = ttsEnabled;

  const speak = useCallback(async (text: string) => {
    if (!isEnabledRef.current) return;
    try {
      await ttsService.speak(text, { speed: ttsSpeed, voice: ttsVoice });
    } catch {
      // TTS failure is non-critical
    }
  }, [ttsSpeed, ttsVoice]);

  const cancel = useCallback(() => {
    ttsService.cancel();
  }, []);

  useEffect(() => {
    return () => {
      ttsService.cancel();
    };
  }, []);

  return { speak, cancel, ttsEnabled };
}
