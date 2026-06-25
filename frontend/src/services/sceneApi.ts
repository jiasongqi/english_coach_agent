import type { SceneSummary, SceneDefinition } from '@/types';
import { apiGet, apiPost } from './apiClient';

export const sceneApi = {
  getScenes: (): Promise<SceneSummary[]> => apiGet('/api/scenes'),
  getScene: (sceneId: string): Promise<SceneDefinition> => apiGet(`/api/scenes/${sceneId}`),
  getRandomScene: (): Promise<{ sceneId: string; sceneName: string; mode: string }> =>
    apiGet('/api/scenes/random'),
  createCustomScene: (
    description: string,
  ): Promise<{ sceneId: string; sceneName: string; description: string }> =>
    apiPost('/api/scenes/custom', { description }),
};
