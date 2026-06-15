import { http, HttpResponse } from 'msw';
import { mockUserBasic, mockUserMemory } from '../data/user';

export const userHandlers = [
  http.get('/api/user/profile', () => {
    return HttpResponse.json({
      userBasic: mockUserBasic,
      memory: mockUserMemory,
    });
  }),
];
