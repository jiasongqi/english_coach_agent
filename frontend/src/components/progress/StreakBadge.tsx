import styles from './StreakBadge.module.css';

interface StreakBadgeProps {
  days: number;
}

export function StreakBadge({ days }: StreakBadgeProps) {
  return (
    <div className={styles.badge}>
      <span className={styles.fire}>🔥</span>
      <span className={styles.count}>{days}</span>
      <span className={styles.text}>天连续</span>
    </div>
  );
}
