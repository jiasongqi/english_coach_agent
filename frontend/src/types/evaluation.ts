export type MistakeTag =
  | 'missing_article'
  | 'wrong_word'
  | 'chinese_input'
  | 'translation_tone'
  | 'incomplete';

export interface MasteryUpdates {
  patterns: Record<string, number>;
  vocabulary: Record<string, number>;
}

export interface EvaluationResult {
  pass: boolean;
  mistakes: MistakeTag[];
  translationese: boolean;
  improvementPoint: string;
  grammarScore: number;
  vocabScore: number;
  fluencyScore: number;
  currentStep: string;
  sceneComplete: boolean;
  masteryUpdates: MasteryUpdates;
}
