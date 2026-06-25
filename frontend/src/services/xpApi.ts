import type { XpInfo, XpHistoryItem } from '@/types';
import { apiGet } from './apiClient';

export const xpApi = {
  getXp: (): Promise<XpInfo> => apiGet('/api/xp'),
  getHistory: (): Promise<XpHistoryItem[]> => apiGet('/api/xp/history'),
};
