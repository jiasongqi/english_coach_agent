import { createBrowserRouter } from 'react-router-dom';
import { AppShell } from '@/components/layout/AppShell';
import { HomePage } from '@/pages/Home/HomePage';
import { PracticePage } from '@/pages/Practice/PracticePage';
import { SpeechPracticePage } from '@/pages/SpeechPractice/SpeechPracticePage';
import { ProgressPage } from '@/pages/Progress/ProgressPage';
import { SettingsPage } from '@/pages/Settings/SettingsPage';

export const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/practice/:sceneId', element: <PracticePage /> },
      { path: '/speech', element: <SpeechPracticePage /> },
      { path: '/progress', element: <ProgressPage /> },
      { path: '/settings', element: <SettingsPage /> },
    ],
  },
]);
