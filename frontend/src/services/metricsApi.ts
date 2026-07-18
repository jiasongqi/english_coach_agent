import { apiGet } from './apiClient';

export interface LearningMetricsSummary {
  total_sessions: number;
  effectiveness_score: number;
  velocity: {
    words_per_session: number;
    patterns_per_session: number;
    improvement_rate: number;
  };
  accuracy_trend: number[];
  error_distribution: Record<string, number>;
  recent_sessions: Array<{
    session_id: string;
    rounds: number;
    accuracy: number;
    new_words: number;
  }>;
}

export interface ErrorAnalysis {
  mistake_book_errors: Record<string, number>;
  reflexion_errors: Record<string, number>;
  session_errors: Record<string, number>;
  total_reflexion_memories: number;
  unresolved_memories: number;
}

export const metricsApi = {
  getLearningMetrics: () =>
    apiGet<LearningMetricsSummary>('/api/metrics/learning'),

  getErrorAnalysis: () =>
    apiGet<ErrorAnalysis>('/api/metrics/errors'),

  getEffectiveness: () =>
    apiGet<{ effectiveness_score: number; total_sessions: number }>('/api/metrics/effectiveness'),
};
