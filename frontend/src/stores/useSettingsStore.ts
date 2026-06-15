import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface SettingsState {
  ttsEnabled: boolean;
  ttsSpeed: number;
  ttsVoice: string | null;
  setTtsEnabled: (v: boolean) => void;
  setTtsSpeed: (v: number) => void;
  setTtsVoice: (v: string) => void;
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      ttsEnabled: true,
      ttsSpeed: 0.9,
      ttsVoice: null,
      setTtsEnabled: (v) => set({ ttsEnabled: v }),
      setTtsSpeed: (v) => set({ ttsSpeed: v }),
      setTtsVoice: (v) => set({ ttsVoice: v }),
    }),
    { name: 'english-coach-settings' },
  ),
);
