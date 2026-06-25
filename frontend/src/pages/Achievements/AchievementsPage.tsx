import { useEffect, useMemo, useState } from 'react';
import type { AchievementSummary } from '@/types';
import { achievementApi } from '@/services/achievementApi';
import { AchievementBadge } from '@/components/feedback/AchievementBadge';
import { XpProgressBar } from '@/components/feedback/XpProgressBar';
import { xpApi } from '@/services/xpApi';
import type { XpInfo } from '@/types';
import styles from './AchievementsPage.module.css';

export default function AchievementsPage() {
  const [achievements, setAchievements] = useState<AchievementSummary | null>(null);
  const [xpInfo, setXpInfo] = useState<XpInfo | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      achievementApi.getAchievements(),
      xpApi.getXp(),
    ]).then(([ach, xp]) => {
      setAchievements(ach);
      setXpInfo(xp);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  const all = achievements?.achievements ?? [];
  const unlocked = useMemo(() => all.filter(a => a.unlocked), [all]);
  const totalEarnedXp = useMemo(
    () => unlocked.reduce((sum, a) => sum + a.rewardXp, 0),
    [unlocked]
  );

  if (loading) {
    return (
      <div className={styles.page}>
        <div className={styles.loading}>Loading...</div>
      </div>
    );
  }

  return (
    <div className={styles.page}>
      {/* Header */}
      <header className={styles.header}>
        <h1 className={styles.title}>🏆 成就殿堂</h1>
        <p className={styles.subtitle}>
          完成挑战，解锁专属奖励
        </p>

        {/* Stats cards */}
        <div className={styles.statCards}>
          <div className={styles.statCard}>
            <span className={styles.statIcon}>🏅</span>
            <span className={styles.statValue}>{achievements?.unlocked}<span className={styles.statUnit}>/{achievements?.total}</span></span>
            <span className={styles.statLabel}>已解锁</span>
          </div>
          <div className={styles.statCard}>
            <span className={styles.statIcon}>⭐</span>
            <span className={styles.statValue}>{totalEarnedXp}<span className={styles.statUnit}> XP</span></span>
            <span className={styles.statLabel}>成就已获经验</span>
          </div>
          <div className={styles.statCard}>
            <span className={styles.statIcon}>🚀</span>
            <span className={styles.statValue}>{unlocked.length === 0 ? '--' : `${Math.round((unlocked.length / all.length) * 100)}%`}</span>
            <span className={styles.statLabel}>完成度</span>
          </div>
        </div>

        {/* XP Progress */}
        {xpInfo && (
          <div className={styles.xpSection}>
            <XpProgressBar
              level={xpInfo.level}
              totalXp={xpInfo.totalXp}
              progressPct={xpInfo.progressPct}
              xpToNextLevel={xpInfo.xpToNextLevel}
            />
            <div className={styles.todayXp}>今日 +{xpInfo.todayXp} XP</div>
          </div>
        )}
      </header>

      {/* Achievement list */}
      <div className={styles.list}>
        {all.map(a => (
          <div
            key={a.id}
            className={`${styles.achCard} ${a.unlocked ? styles.unlocked : styles.locked}`}
          >
            <AchievementBadge {...a} />
          </div>
        ))}
      </div>
    </div>
  );
}
