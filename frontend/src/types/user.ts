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
  // XP fields
  totalXp?: number;
  currentLevel?: number;
  todayXp?: number;
}

// ---- Gamification types ----

export interface XpInfo {
  totalXp: number;
  level: number;
  levelTitle: string;
  progressPct: number;
  todayXp: number;
  xpToNextLevel: number;
}

export interface XpHistoryItem {
  date: string;
  xp: number;
  action: string;
  scene: string;
}

export interface AchievementItem {
  id: string;
  nameCn: string;
  nameEn: string;
  descCn: string;
  icon: string;
  unlocked: boolean;
  unlockedAt: string | null;
  progress: number; // 0-100
  progressLabel: string;
  rewardXp: number;          // XP 奖励数额
  rewardDesc: string;        // 奖励说明（如"解锁随机挑战模式"）
  rewardFeatures: string[];  // 解锁的功能列表
}

export interface AchievementSummary {
  unlocked: number;
  total: number;
  achievements: AchievementItem[];
}

export interface MistakeEntryItem {
  id: string;
  sceneId: string;
  sceneName: string;
  userInput: string;
  correction: string;
  keyWords: string[];
  grammarNotes: string;
  corrected: boolean;
  createdAt: string;
  correctedAt: string | null;
}

export interface MistakesSummary {
  totalMistakes: number;
  totalCorrected: number;
  scenes: Array<{
    sceneId: string;
    sceneName: string;
    total: number;
    corrected: number;
  }>;
  entries: MistakeEntryItem[];
}

export interface SceneWithTheme {
  sceneId: string;
  name: string;
  level: string;
  goal: string;
  icon: string;
  progress: number;
  theme: {
    backgroundGradient: string;
    accentColor: string;
    textColor: string;
    immersionDescription: string;
    emoji: string;
  } | null;
}
