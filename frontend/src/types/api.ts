import type { ChoiceOption } from './chat';
import type { InputMode } from './scene';
import type { MistakeTag, MasteryUpdates } from './evaluation';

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
  | { type: 'end' };

// WebSocket server messages
export type WsServerMessage =
  | WsSessionStarted
  | WsCoachReply
  | WsEvaluation
  | WsError
  | WsSessionEnded;

export interface WsSessionStarted {
  type: 'session_started';
  sessionId: string;
  mode: InputMode;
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

export interface WsEvaluation {
  type: 'evaluation';
  pass: boolean;
  mistakes: MistakeTag[];
  grammarScore: number;
  vocabScore: number;
  fluencyScore: number;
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

// Auth (simplified for MVP - no real auth, just user ID)
export interface AuthState {
  userId: string | null;
  isAuthenticated: boolean;
}
