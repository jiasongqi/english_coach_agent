import type { MistakesSummary, MistakeEntryItem } from '@/types';
import { apiGet, apiPost } from './apiClient';

export const mistakeApi = {
  getAll: (): Promise<MistakesSummary> => apiGet('/api/mistakes'),
  getByScene: (sceneId: string): Promise<MistakeEntryItem[]> => apiGet(`/api/mistakes/${sceneId}`),
  markMastered: (entryId: string): Promise<{ success: boolean }> =>
    apiPost(`/api/mistakes/${entryId}/master`),
};
