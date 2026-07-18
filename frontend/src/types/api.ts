import type { ChoiceOption } from './chat';
import type { InputMode } from './scene';
import type { MistakeTag, MasteryUpdates } from './evaluation';
import type { AchievementSummary, XpInfo } from './user';

// REST API response wrapper
export interface ApiResponse<T> {
  data: T;
  message?: string;
}

// WebSocket client messages
export type WsClientMessage =
  | { type: 'start'; sceneId: string }
  | { type: 'user_input'; text: string }
  | { type: 'user_choice'; choice: 'A' | 'B' | 'C'; text: string }
  | { type: 'end' }
  | { type: 'scene_random' }
  | { type: 'scene_custom'; description: string }
  | { type: 'add_to_notebook'; sentence: string; keyWords: string[]; sceneId: string }
  | { type: 'mark_word_mastered'; entryId: string; word: string }
  | { type: 'get_xp' }
  | { type: 'get_achievements' }
  | { type: 'get_mistakes' }
  | { type: 'get_scenes' };

// WebSocket server messages
export type WsServerMessage =
  | WsSessionReady
  | WsSessionStarted
  | WsCoachReply
  | WsCoachReplyDelta
  | WsCoachReplyDone
  | WsEvaluation
  | WsXpGranted
  | WsTurnScore
  | WsAchievementUnlocked
  | WsNotebookAdded
  | WsSceneMatched
  | WsXpData
  | WsAchievementsData
  | WsMistakesData
  | WsConnected
  | WsReconnecting
  | WsProcessing
  | WsDisconnected
  | WsError
  | WsSessionEnded
  | WsSceneCompleted;

export interface WsSessionReady {
  type: 'session_ready';
  sessionId: string;
  mode: InputMode | 'chat';
  goal?: string;
  vocabHints?: string[];
  patternHints?: string[];
  text: string;
  choices: ChoiceOption[] | null;
  metadata: {
    currentStep: string;
    sceneComplete: boolean;
    improvementPoint: string | null;
    consecutiveFail: number;
  };
}

export interface WsSessionStarted {
  type: 'session_started';
  sessionId: string;
  mode: InputMode | 'chat';
  goal?: string;
  vocabHints?: string[];
  patternHints?: string[];
  xp?: XpInfo;
  achievements?: AchievementSummary;
}

export interface WsCoachReply {
  type: 'coach_reply';
  text: string;
  choices: ChoiceOption[] | null;
  metadata: {
    currentStep: string;
    sceneComplete: boolean;
    improvementPoint: string | null;
    consecutiveFail: number;
  };
}

// Streaming coach reply protocol (LLM fallback turns only — fast-path/cache
// hits still use the single-shot `WsCoachReply` above). One or more
// `coach_reply_delta` messages carry incremental text chunks, followed by
// exactly one `coach_reply_done` with the choices/metadata that used to
// ship inline with `coach_reply`.
export interface WsCoachReplyDelta {
  type: 'coach_reply_delta';
  textChunk: string;
}

export interface WsCoachReplyDone {
  type: 'coach_reply_done';
  choices: ChoiceOption[] | null;
  metadata: {
    currentStep: string;
    sceneComplete: boolean;
    improvementPoint: string | null;
    consecutiveFail: number;
  };
}

export interface WsEvaluation {
  type: 'evaluation';
  pass: boolean;
  mistakes: MistakeTag[];
  grammarScore: number;
  vocabScore: number;
  fluencyScore: number;
  improvementPoint?: string | null;
  translationTone: boolean;
  translationDetail: {
    category: string;
    pattern: string;
    suggestion: string;
    confidence: number;
  } | null;
  masteryUpdates: MasteryUpdates;
}

export interface WsError {
  type: 'error';
  code: string;
  message: string;
}

export interface WsSessionEnded {
  type: 'session_ended';
  reason: string;
}

export interface WsSceneCompleted {
  type: 'scene_completed';
  text: string;
  xpGranted?: {
    amount: number;
    total_xp?: number;
    totalXp?: number;
    current_level?: number;
    currentLevel?: number;
  };
  metadata: {
    currentStep: string;
    sceneComplete: boolean;
    improvementPoint: string | null;
    consecutiveFail: number;
  };
}

export interface WsConnected {
  type: 'connected';
}

export interface WsReconnecting {
  type: 'reconnecting';
  delay: number;
}

export interface WsProcessing {
  type: 'processing';
}

export interface WsDisconnected {
  type: 'disconnected';
}

// Auth (simplified for MVP - no real auth, just user ID)
export interface AuthState {
  userId: string | null;
  isAuthenticated: boolean;
}

// ---- New gamification WS messages ----

export interface WsXpGranted {
  type: 'xp_granted';
  xp: number;
  newTotal: number;
  levelUp: boolean;
  newLevel: number | null;
  score: number; // 60-100
  encouragementCn: string;
  encouragementEn: string;
  grammarScore: number;
  vocabScore: number;
  fluencyScore: number;
}

export interface WsTurnScore {
  type: 'turn_score';
  score: number;
  encouragementCn: string;
  encouragementEn: string;
  grammarScore: number;
  vocabScore: number;
  fluencyScore: number;
}

export interface WsAchievementUnlocked {
  type: 'achievement_unlocked';
  achievements: Array<{
    id: string;
    nameCn: string;
    nameEn: string;
    icon: string;
  }>;
}

export interface WsNotebookAdded {
  type: 'notebook_added';
  entryId: string;
  sentence: string;
  keyWords: string[];
  sceneId: string;
  sceneName: string;
}

export interface WsSceneMatched {
  type: 'scene_matched';
  sceneId: string;
  sceneName: string;
  mode: 'random' | 'weak_area' | 'custom';
  theme: SceneThemeData | null;
}

export interface SceneThemeData {
  backgroundGradient: string;
  accentColor: string;
  textColor: string;
  particleColor: string;
  immersionDescription: string;
  emoji: string;
}

// Response data types for query messages
export interface WsXpData {
  type: 'xp_data';
  totalXp: number;
  level: number;
  levelTitle: string;
  progressPct: number;
  todayXp: number;
  xpToNextLevel: number;
}

export interface WsAchievementsData {
  type: 'achievements_data';
  unlocked: number;
  total: number;
  achievements: Array<{
    id: string;
    nameCn: string;
    nameEn: string;
    descCn: string;
    icon: string;
    unlocked: boolean;
    unlockedAt: string | null;
  }>;
}

export interface WsMistakesData {
  type: 'mistakes_data';
  totalMistakes: number;
  totalCorrected: number;
  scenes: Array<{
    sceneId: string;
    sceneName: string;
    total: number;
    corrected: number;
  }>;
  entries: Array<{
    id: string;
    sceneId: string;
    sceneName: string;
    userInput: string;
    correction: string;
    keyWords: string[];
    grammarNotes: string;
    corrected: boolean;
    createdAt: string;
  }>;
}
