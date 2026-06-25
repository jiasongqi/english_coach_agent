import { http, HttpResponse } from 'msw';
import { mockScenes, mockSceneDetails } from '../data/scenes';

const sceneThemes: Record<string, { backgroundGradient: string; accentColor: string; textColor: string; particleColor: string; immersionDescription: string; emoji: string }> = {
  fast_food_order: {
    backgroundGradient: 'linear-gradient(135deg, #FF6B35 0%, #F7931E 50%, #FFD93D 100%)',
    accentColor: '#FF6B35',
    textColor: '#FFFFFF',
    particleColor: '#FFD93D',
    immersionDescription: 'Welcome to a fast food restaurant! The smell of fries is in the air.',
    emoji: '🍔',
  },
  self_introduction: {
    backgroundGradient: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
    accentColor: '#7C5CFC',
    textColor: '#FFFFFF',
    particleColor: '#A78BFA',
    immersionDescription: "You're at a social gathering, meeting new people.",
    emoji: '👋',
  },
  supermarket_shopping: {
    backgroundGradient: 'linear-gradient(135deg, #11998e 0%, #38ef7d 100%)',
    accentColor: '#11998e',
    textColor: '#FFFFFF',
    particleColor: '#38ef7d',
    immersionDescription: "You're shopping at a supermarket, looking for groceries.",
    emoji: '🛒',
  },
};

export const sceneHandlers = [
  http.get('/api/scenes', () => {
    const scenesWithTheme = mockScenes.map(s => ({
      ...s,
      theme: sceneThemes[s.sceneId] || null,
    }));
    return HttpResponse.json(scenesWithTheme);
  }),

  http.get('/api/scenes/random', () => {
    const ids = Object.keys(mockSceneDetails);
    const randomId = ids[Math.floor(Math.random() * ids.length)];
    const scene = mockScenes.find(s => s.sceneId === randomId);
    const theme = sceneThemes[randomId] || null;
    return HttpResponse.json({
      sceneId: randomId,
      sceneName: scene?.name || 'Random Scene',
      mode: 'random',
      theme,
    });
  }),

  http.post('/api/scenes/custom', async ({ request }) => {
    const body = await request.json() as { description: string };
    return HttpResponse.json({
      sceneId: `custom_${Date.now()}`,
      sceneName: body.description.slice(0, 30),
      description: body.description,
    });
  }),

  http.get('/api/scenes/:sceneId', ({ params }) => {
    const sceneId = params.sceneId as string;
    const scene = mockSceneDetails[sceneId];
    if (!scene) {
      return new HttpResponse(null, { status: 404 });
    }
    const theme = sceneThemes[sceneId] || null;
    return HttpResponse.json({
      ...scene,
      theme,
      immersion: theme ? {
        sceneDescriptionZh: '你正在这个场景中进行对话练习...',
        sceneDescriptionEn: theme.immersionDescription,
        emoji: theme.emoji,
        painPoints: ['不敢开口', '词汇不够'],
        difficultyLevel: 1,
        estimatedMinutes: 10,
      } : null,
    });
  }),
];
