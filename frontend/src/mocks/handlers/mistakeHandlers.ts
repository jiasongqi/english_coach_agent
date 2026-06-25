import { http, HttpResponse } from 'msw';
import { mockMistakes } from '../data/mistakes';

export const mistakeHandlers = [
  http.get('/api/mistakes', () => {
    return HttpResponse.json(mockMistakes);
  }),

  http.get('/api/mistakes/:sceneId', ({ params }) => {
    const sceneId = params.sceneId as string;
    const entries = mockMistakes.entries.filter(e => e.sceneId === sceneId);
    return HttpResponse.json(entries);
  }),

  http.post('/api/mistakes/:entryId/master', ({ params }) => {
    const entryId = params.entryId as string;
    const entry = mockMistakes.entries.find(e => e.id === entryId);
    if (!entry) {
      return new HttpResponse(null, { status: 404 });
    }
    entry.corrected = true;
    entry.correctedAt = new Date().toISOString();
    // Update counts
    const scene = mockMistakes.scenes.find(s => s.sceneId === entry.sceneId);
    if (scene) {
      scene.corrected = Math.min(scene.corrected + 1, scene.total);
    }
    mockMistakes.totalCorrected = Math.min(mockMistakes.totalCorrected + 1, mockMistakes.totalMistakes);
    return HttpResponse.json({ success: true });
  }),
];
