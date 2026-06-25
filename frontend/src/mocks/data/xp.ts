import type { XpInfo } from '@/types';

export const mockXp: XpInfo = {
  totalXp: 350,
  level: 3,
  levelTitle: 'Lv.3 初学者',
  progressPct: 50,
  todayXp: 85,
  xpToNextLevel: 250,
};

export const mockXpHistory = [
  { date: '2026-06-25', xp: 25, action: 'step_pass', scene: 'fast_food_order' },
  { date: '2026-06-25', xp: 15, action: 'word_mastered', scene: 'fast_food_order' },
  { date: '2026-06-25', xp: 10, action: 'step_pass', scene: 'self_introduction' },
  { date: '2026-06-24', xp: 50, action: 'scene_complete', scene: 'supermarket_shopping' },
  { date: '2026-06-24', xp: 10, action: 'step_pass', scene: 'supermarket_shopping' },
  { date: '2026-06-23', xp: 50, action: 'scene_complete', scene: 'fast_food_order' },
];

// Encouragement messages by score range
export const encouragementMap: Record<string, { cn: string; en: string }> = {
  '60-70': { cn: '已经开口说了！这是最难的一步 🌱', en: 'You spoke up! That is the hardest part.' },
  '71-80': { cn: '表达很自然！继续保持这个节奏 💪', en: 'Great expression! Keep this rhythm going.' },
  '81-90': { cn: '用词很棒！听起来很地道 🔥', en: 'Great word choice! Sounds very natural.' },
  '91-100': { cn: '非常流利！接近母语水平 👏', en: 'Very fluent! Almost native-level.' },
};

export function getEncouragement(score: number): { cn: string; en: string } {
  if (score <= 70) return encouragementMap['60-70'];
  if (score <= 80) return encouragementMap['71-80'];
  if (score <= 90) return encouragementMap['81-90'];
  return encouragementMap['91-100'];
}

export function generateScore(): { score: number; grammar: number; vocab: number; fluency: number } {
  const grammar = 0.55 + Math.random() * 0.4;
  const vocab = 0.55 + Math.random() * 0.4;
  const fluency = 0.55 + Math.random() * 0.4;
  const score = Math.round(((grammar + vocab + fluency) / 3) * 100);
  return {
    score: Math.max(60, Math.min(100, score)),
    grammar: Math.round(grammar * 100) / 100,
    vocab: Math.round(vocab * 100) / 100,
    fluency: Math.round(fluency * 100) / 100,
  };
}
