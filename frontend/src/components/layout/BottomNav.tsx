import { NavLink } from 'react-router-dom';
import styles from './BottomNav.module.css';

const navItems = [
  { to: '/', label: '首页', icon: '🏠' },
  { to: '/achievements', label: '成就', icon: '🏆' },
  { to: '/mistakes', label: '错题本', icon: '📖' },
  { to: '/progress', label: '进度', icon: '📊' },
  { to: '/settings', label: '设置', icon: '⚙️' },
];

export function BottomNav() {
  return (
    <nav className={styles.nav}>
      {navItems.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          className={({ isActive }) =>
            `${styles.navItem} ${isActive ? styles.active : ''}`
          }
          end={item.to === '/'}
        >
          <span className={styles.icon}>{item.icon}</span>
          <span className={styles.label}>{item.label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
