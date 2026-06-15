import { useEffect, useState } from 'react';
import { useUserStore } from '@/stores/useUserStore';
import { StreakBadge } from '@/components/progress/StreakBadge';
import { MasteryRing } from '@/components/progress/MasteryRing';
import { VocabList } from '@/components/progress/VocabList';
import { LoadingSpinner } from '@/components/shared/LoadingSpinner';
import { apiGet } from '@/services/apiClient';
import type { ProgressData } from '@/types';
import { MISTAKE_LABELS } from '@/utils/constants';
import { formatDuration } from '@/utils/formatters';
import styles from './ProgressPage.module.css';

export function ProgressPage() {
  const { userBasic, fetchProfile } = useUserStore();
  const [progress, setProgress] = useState<ProgressData | null>(null);
  const [activeTab, setActiveTab] = useState<'vocab' | 'grammar' | 'errors'>('vocab');

  useEffect(() => {
    fetchProfile();
    apiGet<ProgressData>('/api/progress').then(setProgress).catch(() => {});
  }, [fetchProfile]);

  if (!progress) {
    return <LoadingSpinner />;
  }

  const maxError = Math.max(...progress.errorDistribution.map(e => e.count), 1);

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}>学习进度</h1>
      </header>

      <div className={styles.overview}>
        {userBasic && <StreakBadge days={userBasic.streakDays} />}
        <div className={styles.rings}>
          <MasteryRing value={progress.overallMastery} label="总掌握度" />
          <MasteryRing value={progress.vocabMastered / Math.max(progress.vocabMastered + progress.vocabLearning + progress.vocabWeak, 1)} label="词汇" />
        </div>
        <div className={styles.timeInfo}>
          累计练习 {formatDuration(progress.totalPracticeMinutes)}
        </div>
      </div>

      <div className={styles.tabs}>
        {(['vocab', 'grammar', 'errors'] as const).map((tab) => (
          <button
            key={tab}
            className={`${styles.tab} ${activeTab === tab ? styles.activeTab : ''}`}
            onClick={() => setActiveTab(tab)}
          >
            {tab === 'vocab' ? '词汇' : tab === 'grammar' ? '句型' : '错误分析'}
          </button>
        ))}
      </div>

      <div className={styles.tabContent}>
        {activeTab === 'vocab' && <VocabList items={progress.vocabulary} />}
        {activeTab === 'grammar' && (
          <div className={styles.patternList}>
            {progress.grammarPatterns.map((p) => (
              <div key={p.pattern} className={styles.patternItem}>
                <div className={styles.patternHeader}>
                  <span className={styles.patternText}>{p.pattern}</span>
                  <span className={styles.patternPercent}>{Math.round(p.mastery * 100)}%</span>
                </div>
                <div className={styles.patternBar}>
                  <div className={styles.patternFill} style={{ width: `${p.mastery * 100}%` }} />
                </div>
              </div>
            ))}
          </div>
        )}
        {activeTab === 'errors' && (
          <div className={styles.errorChart}>
            {progress.errorDistribution.map((e) => (
              <div key={e.tag} className={styles.errorItem}>
                <span className={styles.errorLabel}>{MISTAKE_LABELS[e.tag] || e.tag}</span>
                <div className={styles.errorBarContainer}>
                  <div className={styles.errorBar}>
                    <div className={styles.errorFill} style={{ width: `${(e.count / maxError) * 100}%` }} />
                  </div>
                  <span className={styles.errorCount}>{e.count}次</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
