import type { Level } from '@/types';

export const ROUTES = {
  HOME: '/',
  PRACTICE: '/practice/:sceneId',
  PROGRESS: '/progress',
  SETTINGS: '/settings',
} as const;

export const LEVELS: Level[] = ['L1', 'L2', 'L3', 'L4'];

export const LEVEL_INFO: Record<Level, { label: string; description: string; maxWords: number; mode: 'choice' | 'free' }> = {
  L1: { label: 'L1', description: '零基础', maxWords: 5, mode: 'choice' },
  L2: { label: 'L2', description: '初级', maxWords: 8, mode: 'free' },
  L3: { label: 'L3', description: '中级', maxWords: 999, mode: 'free' },
  L4: { label: 'L4', description: '高级', maxWords: 999, mode: 'free' },
};

export const MISTAKE_LABELS: Record<string, string> = {
  missing_article: '缺少冠词',
  wrong_word: '用词错误',
  chinese_input: '中文输入',
  translation_tone: '中式英语',
  incomplete: '回答不完整',
};

export const SCENE_ICONS: Record<string, string> = {
  fast_food_order: '🍔',
  self_introduction: '👋',
  supermarket_shopping: '🛒',
};
