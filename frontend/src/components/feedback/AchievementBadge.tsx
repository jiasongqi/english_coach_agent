import styles from './AchievementBadge.module.css';

interface AchievementBadgeProps {
  icon: string;
  nameCn: string;
  nameEn: string;
  descCn: string;
  unlocked: boolean;
  progress: number;
  progressLabel: string;
  rewardXp: number;
  rewardDesc: string;
  rewardFeatures: string[];
}

export function AchievementBadge({
  icon,
  nameCn,
  nameEn,
  descCn,
  unlocked,
  progress,
  progressLabel,
  rewardXp,
  rewardDesc,
  rewardFeatures,
}: AchievementBadgeProps) {
  return (
    <div className={`${styles.badge} ${unlocked ? styles.unlocked : styles.locked}`}>
      {/* Icon section */}
      <div className={styles.iconWrap}>
        <span className={styles.icon}>{unlocked ? icon : '🔒'}</span>
        {unlocked && <div className={styles.glow} />}
      </div>

      {/* Main info */}
      <div className={styles.info}>
        <div className={styles.nameRow}>
          <span className={styles.nameCn}>{nameCn}</span>
          {!unlocked && (
            <span className={styles.xpTag}>+{rewardXp} XP</span>
          )}
        </div>
        <div className={styles.nameEn}>{nameEn}</div>
        <div className={styles.desc}>{descCn}</div>

        {/* Progress (locked only) */}
        {!unlocked && (
          <div className={styles.progressWrap}>
            <div className={styles.progressBar}>
              <div
                className={styles.progressFill}
                style={{ width: `${progress}%` }}
              />
            </div>
            <span className={styles.progressLabel}>{progressLabel}</span>
          </div>
        )}

        {/* Rewards section */}
        {unlocked && (
          <div className={styles.rewards}>
            <div className={styles.rewardHeader}>
              <span className={styles.rewardTitle}>🎁 已获得奖励</span>
              <span className={styles.rewardXp}>+{rewardXp} XP</span>
            </div>
            <div className={styles.rewardDesc}>{rewardDesc}</div>
            <ul className={styles.featureList}>
              {rewardFeatures.map((f, i) => (
                <li key={i} className={styles.featureItem}>{f}</li>
              ))}
            </ul>
          </div>
        )}

        {!unlocked && (
          <div className={styles.rewardsPreview}>
            <div className={styles.rewardHeader}>
              <span className={styles.rewardTitle}>🔒 解锁后获得</span>
              <span className={styles.rewardXp}>+{rewardXp} XP</span>
            </div>
            <ul className={styles.featureList}>
              {rewardFeatures.map((f, i) => (
                <li key={i} className={styles.featureItem}>{f}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
