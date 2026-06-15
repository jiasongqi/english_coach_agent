import type { UserBasic, UserMemory } from '@/types';

export const mockUserBasic: UserBasic = {
  userId: 'u001',
  currentLevel: 'L1',
  streakDays: 3,
  totalPracticeMinutes: 45,
};

export const mockUserMemory: UserMemory = {
  vocabulary: {
    mastered: ['hello', 'yes', 'no', 'please', 'thank'],
    learning: ['pizza', 'juice', 'burger', "I'd like"],
    weak: ['hamburger', 'dollars'],
  },
  grammar: {
    masteredPatterns: ['Hello ...'],
    learningPatterns: ["I'd like ...", 'Can I have ...'],
    commonErrors: ['missing_article', 'wrong_word'],
  },
  phonetics: { weakPhonemes: [] },
  sceneProgress: { fast_food_order: 0, self_introduction: 0, supermarket_shopping: 0 },
  recentErrors: [],
};
