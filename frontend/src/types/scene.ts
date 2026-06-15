export type Level = 'L1' | 'L2' | 'L3' | 'L4';
export type InputMode = 'choice' | 'free';

export interface SceneStep {
  id: string;
  requiredWords: string[];
  requiredPatterns: string[];
}

export interface DialogueLine {
  role: 'coach' | 'user';
  text?: string;
  expected?: string;
}

export interface SuccessCondition {
  patternsMatched: number;
  wordsMatched: number;
  maxRounds: number;
}

export interface SceneDefinition {
  sceneId: string;
  name: string;
  level: Level;
  goal: string;
  difficulty: string;
  requiredPatterns: string[];
  requiredWords: string[];
  dialogueScript: DialogueLine[];
  successCondition: SuccessCondition;
  progression: SceneStep[];
  mode: InputMode;
}

export interface SceneSummary {
  sceneId: string;
  name: string;
  level: Level;
  goal: string;
  icon: string;
  progress: number; // 0-100
}
