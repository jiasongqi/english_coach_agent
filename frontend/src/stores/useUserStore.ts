import { create } from 'zustand';
import type { UserBasic, UserMemory, Level, MasteryUpdates } from '@/types';
import { userApi } from '@/services/userApi';
import { ensureAuth } from '@/services/authApi';

interface UserState {
  userBasic: UserBasic | null;
  memory: UserMemory | null;
  isLoading: boolean;
  error: string | null;
  fetchProfile: () => Promise<void>;
  updateLevel: (level: Level) => void;
  applyMasteryUpdates: (updates: MasteryUpdates) => void;
}

export const useUserStore = create<UserState>((set, get) => ({
  userBasic: null,
  memory: null,
  isLoading: false,
  error: null,

  fetchProfile: async () => {
    set({ isLoading: true, error: null });
    try {
      await ensureAuth();
      const data = await userApi.getProfile();
      set({ userBasic: data.userBasic, memory: data.memory, isLoading: false });
    } catch (e) {
      set({ error: (e as Error).message, isLoading: false });
    }
  },

  updateLevel: (level) => {
    const { userBasic } = get();
    if (userBasic) {
      set({ userBasic: { ...userBasic, currentLevel: level } });
    }
  },

  applyMasteryUpdates: (updates) => {
    const { memory } = get();
    if (!memory) return;
    const newVocab = { ...memory.vocabulary };
    for (const [word, delta] of Object.entries(updates.vocabulary)) {
      if (!newVocab.learning.includes(word) && !newVocab.mastered.includes(word)) {
        newVocab.learning = [...newVocab.learning, word];
      }
      if (delta > 0.7 && !newVocab.mastered.includes(word)) {
        newVocab.mastered = [...newVocab.mastered, word];
        newVocab.learning = newVocab.learning.filter(w => w !== word);
        newVocab.weak = newVocab.weak.filter(w => w !== word);
      }
    }
    set({ memory: { ...memory, vocabulary: newVocab } });
  },
}));
