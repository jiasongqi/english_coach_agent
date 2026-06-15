import type { SceneSummary, SceneDefinition } from '@/types';
import { apiGet } from './apiClient';

export const sceneApi = {
  getScenes: (): Promise<SceneSummary[]> => apiGet('/api/scenes'),
  getScene: (sceneId: string): Promise<SceneDefinition> => apiGet(`/api/scenes/${sceneId}`),
};
