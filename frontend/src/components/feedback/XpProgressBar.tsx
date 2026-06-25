import styles from './XpProgressBar.module.css';

interface XpProgressBarProps {
  level: number;
  totalXp: number;
  progressPct: number;
  xpToNextLevel: number;
  compact?: boolean;
}

export function XpProgressBar({
  level,
  totalXp,
  progressPct,
  xpToNextLevel,
  compact = false,
}: XpProgressBarProps) {
  const levelTitle = getLevelTitle(level);

  if (compact) {
    return (
      <div className={styles.compact}>
        <span className={styles.levelBadge}>Lv.{level}</span>
        <div className={styles.compactTrack}>
          <div
            className={styles.compactFill}
            style={{ width: `${Math.min(100, progressPct)}%` }}
          />
        </div>
        <span className={styles.compactXp}>{totalXp} XP</span>
      </div>
    );
  }

  return (
    <div className={styles.bar}>
      <div className={styles.header}>
        <span className={styles.levelTitle}>Lv.{level} {levelTitle}</span>
        <span className={styles.xpCount}>{totalXp} / {totalXp + xpToNextLevel} XP</span>
      </div>
      <div className={styles.track}>
        <div
          className={styles.fill}
          style={{ width: `${Math.min(100, progressPct)}%` }}
        />
      </div>
    </div>
  );
}

function getLevelTitle(level: number): string {
  if (level <= 2) return '新手';
  if (level <= 4) return '初学者';
  if (level <= 6) return '进阶者';
  if (level <= 8) return '熟练者';
  if (level <= 10) return '达人';
  return '大师';
}
