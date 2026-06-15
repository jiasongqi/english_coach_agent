import type { ProgressData } from '@/types';

export const mockProgress: ProgressData = {
  streakDays: 3,
  totalPracticeMinutes: 45,
  overallMastery: 0.35,
  vocabMastered: 5,
  vocabLearning: 4,
  vocabWeak: 2,
  grammarPatterns: [
    { pattern: "I'd like ...", mastery: 0.6 },
    { pattern: 'Can I have ...', mastery: 0.3 },
    { pattern: 'Hello ...', mastery: 0.9 },
    { pattern: 'Thank you ...', mastery: 0.7 },
  ],
  errorDistribution: [
    { tag: 'missing_article', count: 8 },
    { tag: 'wrong_word', count: 5 },
    { tag: 'chinese_input', count: 3 },
    { tag: 'translation_tone', count: 2 },
    { tag: 'incomplete', count: 1 },
  ],
  vocabulary: [
    { word: 'hello', mastery: 0.95, status: 'mastered' },
    { word: 'yes', mastery: 0.9, status: 'mastered' },
    { word: 'no', mastery: 0.88, status: 'mastered' },
    { word: 'please', mastery: 0.85, status: 'mastered' },
    { word: 'thank', mastery: 0.82, status: 'mastered' },
    { word: 'pizza', mastery: 0.6, status: 'learning' },
    { word: 'juice', mastery: 0.45, status: 'learning' },
    { word: 'burger', mastery: 0.5, status: 'learning' },
    { word: "I'd like", mastery: 0.55, status: 'learning' },
    { word: 'hamburger', mastery: 0.2, status: 'weak' },
    { word: 'dollars', mastery: 0.15, status: 'weak' },
  ],
};
