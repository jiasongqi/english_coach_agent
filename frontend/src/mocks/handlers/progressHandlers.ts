import { http, HttpResponse } from 'msw';
import { mockProgress } from '../data/progress';

export const progressHandlers = [
  http.get('/api/progress', () => {
    return HttpResponse.json(mockProgress);
  }),
];
