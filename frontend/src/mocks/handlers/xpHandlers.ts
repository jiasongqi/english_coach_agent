import { http, HttpResponse } from 'msw';
import { mockXp, mockXpHistory } from '../data/xp';

export const xpHandlers = [
  http.get('/api/xp', () => {
    return HttpResponse.json(mockXp);
  }),
  http.get('/api/xp/history', () => {
    return HttpResponse.json(mockXpHistory);
  }),
];
