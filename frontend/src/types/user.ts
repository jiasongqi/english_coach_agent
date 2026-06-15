import type { Level } from './scene';

export interface UserBasic {
  userId: string;
  currentLevel: Level;
  streakDays: number;
  totalPracticeMinutes: number;
}

export interface VocabularyData {
  mastered: string[];
  learning: string[];
  weak: string[];
}

export interface GrammarData {
  masteredPatterns: string[];
  learningPatterns: string[];
  commonErrors: string[];
}

export interface UserMemory {
  vocabulary: VocabularyData;
  grammar: GrammarData;
  phonetics: { weakPhonemes: string[] };
  sceneProgress: Record<string, number>;
  recentErrors: string[];
}

export interface VocabItem {
  word: string;
  mastery: number;
  status: 'mastered' | 'learning' | 'weak';
}

export interface PatternItem {
  pattern: string;
  mastery: number;
}

export interface ErrorDistribution {
  tag: string;
  count: number;
}

export interface ProgressData {
  streakDays: number;
  totalPracticeMinutes: number;
  overallMastery: number;
  vocabMastered: number;
  vocabLearning: number;
  vocabWeak: number;
  grammarPatterns: PatternItem[];
  errorDistribution: ErrorDistribution[];
  vocabulary: VocabItem[];
}
