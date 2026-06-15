import { create } from 'zustand';
import type { SceneSummary, SceneDefinition } from '@/types';
import { sceneApi } from '@/services/sceneApi';

interface SceneState {
  scenes: SceneSummary[];
  currentScene: SceneDefinition | null;
  isLoading: boolean;
  fetchSceneList: () => Promise<void>;
  fetchScene: (sceneId: string) => Promise<void>;
  clearCurrentScene: () => void;
}

export const useSceneStore = create<SceneState>((set) => ({
  scenes: [],
  currentScene: null,
  isLoading: false,

  fetchSceneList: async () => {
    set({ isLoading: true });
    try {
      const scenes = await sceneApi.getScenes();
      set({ scenes, isLoading: false });
    } catch {
      set({ isLoading: false });
    }
  },

  fetchScene: async (sceneId) => {
    set({ isLoading: true });
    try {
      const currentScene = await sceneApi.getScene(sceneId);
      set({ currentScene, isLoading: false });
    } catch {
      set({ isLoading: false });
    }
  },

  clearCurrentScene: () => set({ currentScene: null }),
}));
