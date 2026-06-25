import { http, HttpResponse } from 'msw';
import { mockAchievements } from '../data/achievements';

export const achievementHandlers = [
  http.get('/api/achievements', () => {
    return HttpResponse.json(mockAchievements);
  }),
];
