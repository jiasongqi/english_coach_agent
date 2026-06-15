import { http, HttpResponse } from 'msw';
import { mockScenes, mockSceneDetails } from '../data/scenes';

export const sceneHandlers = [
  http.get('/api/scenes', () => {
    return HttpResponse.json(mockScenes);
  }),

  http.get('/api/scenes/:sceneId', ({ params }) => {
    const sceneId = params.sceneId as string;
    const scene = mockSceneDetails[sceneId];
    if (!scene) {
      return new HttpResponse(null, { status: 404 });
    }
    return HttpResponse.json(scene);
  }),
];
