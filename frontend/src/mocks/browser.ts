import { setupWorker } from 'msw/browser';
import { sceneHandlers } from './handlers/sceneHandlers';
import { userHandlers } from './handlers/userHandlers';
import { progressHandlers } from './handlers/progressHandlers';

export const worker = setupWorker(
  ...sceneHandlers,
  ...userHandlers,
  ...progressHandlers,
);
