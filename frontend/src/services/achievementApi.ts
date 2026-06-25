import type { AchievementSummary } from '@/types';
import { apiGet } from './apiClient';

export const achievementApi = {
  getAchievements: (): Promise<AchievementSummary> => apiGet('/api/achievements'),
};
