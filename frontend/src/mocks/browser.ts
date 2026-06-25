import { setupWorker } from 'msw/browser';
import { sceneHandlers } from './handlers/sceneHandlers';
import { userHandlers } from './handlers/userHandlers';
import { progressHandlers } from './handlers/progressHandlers';
import { xpHandlers } from './handlers/xpHandlers';
import { achievementHandlers } from './handlers/achievementHandlers';
import { mistakeHandlers } from './handlers/mistakeHandlers';

export const worker = setupWorker(
  ...sceneHandlers,
  ...userHandlers,
  ...progressHandlers,
  ...xpHandlers,
  ...achievementHandlers,
  ...mistakeHandlers,
);
