export type ChatRole = 'coach' | 'user' | 'system';

export interface ChoiceOption {
  label: 'A' | 'B' | 'C';
  text: string;
}

export interface ChatMessage {
  id: string;
  role: ChatRole;
  text: string;
  timestamp: number;
  choices?: ChoiceOption[];
  /** True while a coach reply is still being streamed in via `coach_reply_delta`. */
  isStreaming?: boolean;
  evaluation?: {
    pass: boolean;
    improvementPoint?: string;
    mistakes?: string[];
    grammarScore?: number;
    vocabScore?: number;
    fluencyScore?: number;
    translationTone?: boolean;
  };
}
