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
  evaluation?: {
    pass: boolean;
    improvementPoint?: string;
  };
}
