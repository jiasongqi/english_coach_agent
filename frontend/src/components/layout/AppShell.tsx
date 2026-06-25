import styles from './AppShell.module.css';
import { BottomNav } from './BottomNav';
import { Outlet, useLocation } from 'react-router-dom';

export function AppShell() {
  const location = useLocation();
  const isPractice = location.pathname.startsWith('/practice') || location.pathname.startsWith('/speech');

  return (
    <div className={styles.shell}>
      <main className={`${styles.main} ${isPractice ? styles.fullscreen : ''}`}>
        <Outlet />
      </main>
      {!isPractice && <BottomNav />}
    </div>
  );
}
