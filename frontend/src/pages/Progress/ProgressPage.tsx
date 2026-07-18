import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useUserStore } from '@/stores/useUserStore';
import { StreakBadge } from '@/components/progress/StreakBadge';
import { MasteryRing } from '@/components/progress/MasteryRing';
import { VocabList } from '@/components/progress/VocabList';
import { LoadingSpinner } from '@/components/shared/LoadingSpinner';
import { apiGet } from '@/services/apiClient';
import { metricsApi, type LearningMetricsSummary } from '@/services/metricsApi';
import type { ProgressData, XpInfo } from '@/types';
import { MISTAKE_LABELS } from '@/utils/constants';
import { formatDuration } from '@/utils/formatters';
import styles from './ProgressPage.module.css';

const FALLBACK_PROGRESS: ProgressData = {
  streakDays: 0,
  totalPracticeMinutes: 0,
  overallMastery: 0,
  vocabMastered: 0,
  vocabLearning: 0,
  vocabWeak: 0,
  grammarPatterns: [],
  errorDistribution: [
    { tag: 'missing_article', count: 8 },
    { tag: 'wrong_word', count: 5 },
    { tag: 'chinese_input', count: 3 },
  ],
  vocabulary: [],
};

const FALLBACK_XP: XpInfo = {
  totalXp: 0,
  level: 1,
  levelTitle: 'Lv.1 新手',
  progressPct: 0,
  todayXp: 0,
  xpToNextLevel: 100,
};

export function ProgressPage() {
  const navigate = useNavigate();
  const { userBasic, fetchProfile } = useUserStore();
  const [progress, setProgress] = useState<ProgressData | null>(null);
  const [xp, setXp] = useState<XpInfo | null>(null);
  const [metrics, setMetrics] = useState<LearningMetricsSummary | null>(null);
  const [activeTab, setActiveTab] = useState<'vocab' | 'grammar' | 'errors'>('vocab');

  useEffect(() => {
    fetchProfile();
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 5000);

    Promise.all([
      apiGet<ProgressData>('/api/progress').catch(() => FALLBACK_PROGRESS),
      apiGet<XpInfo>('/api/xp').catch(() => FALLBACK_XP),
      metricsApi.getLearningMetrics().catch(() => null),
    ]).then(([p, x, m]) => {
      setProgress(p);
      setXp(x);
      setMetrics(m);
      clearTimeout(timer);
    });
  }, [fetchProfile]);

  if (!progress || !xp) {
    return (
      <div className={styles.page}>
        <LoadingSpinner />
      </div>
    );
  }

  const maxError = Math.max(...progress.errorDistribution.map(e => e.count), 1);
  const vocabTotal = progress.vocabMastered + progress.vocabLearning + progress.vocabWeak || 1;
  const vocabMastery = progress.vocabMastered / vocabTotal;

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}>学习进度</h1>
      </header>

      {/* Overview: Streak + Rings */}
      <div className={styles.overview}>
        {userBasic && <StreakBadge days={userBasic.streakDays} />}
        <div className={styles.rings}>
          <MasteryRing value={progress.overallMastery} label="总掌握度" />
          <MasteryRing value={vocabMastery} label="词汇" />
        </div>
        <div className={styles.timeInfo}>
          累计练习 {formatDuration(progress.totalPracticeMinutes)}
        </div>
      </div>

      {/* Tabs */}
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

      {/* Tab Content */}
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
                  <div
                    className={styles.patternFill}
                    style={{ width: `${p.mastery * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
        {activeTab === 'errors' && (
          <div className={styles.errorChart}>
            {progress.errorDistribution.map((e) => (
              <div key={e.tag} className={styles.errorItem}>
                <span className={styles.errorLabel}>
                  {MISTAKE_LABELS[e.tag] || e.tag}
                </span>
                <div className={styles.errorBarContainer}>
                  <div className={styles.errorBar}>
                    <div
                      className={styles.errorFill}
                      style={{ width: `${(e.count / maxError) * 100}%` }}
                    />
                  </div>
                  <span className={styles.errorCount}>{e.count}次</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Learning Insights (from metrics API) */}
      {metrics && metrics.total_sessions > 0 && (
        <div className={styles.suggestCard}>
          <div className={styles.suggestTitle}>📊 学习洞察</div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', marginTop: '8px' }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '24px', fontWeight: 700, color: '#22c55e' }}>
                {metrics.effectiveness_score}
              </div>
              <div style={{ fontSize: '12px', color: '#94a3b8' }}>效果评分</div>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '24px', fontWeight: 700, color: '#3b82f6' }}>
                {metrics.total_sessions}
              </div>
              <div style={{ fontSize: '12px', color: '#94a3b8' }}>练习次数</div>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '24px', fontWeight: 700, color: '#f59e0b' }}>
                {metrics.velocity.words_per_session}
              </div>
              <div style={{ fontSize: '12px', color: '#94a3b8' }}>新词/次</div>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '24px', fontWeight: 700, color: metrics.velocity.improvement_rate >= 0 ? '#22c55e' : '#ef4444' }}>
                {metrics.velocity.improvement_rate >= 0 ? '↑' : '↓'} {Math.abs(metrics.velocity.improvement_rate * 100).toFixed(0)}%
              </div>
              <div style={{ fontSize: '12px', color: '#94a3b8' }}>进步趋势</div>
            </div>
          </div>
          {metrics.accuracy_trend.length > 1 && (
            <div style={{ marginTop: '12px' }}>
              <div style={{ fontSize: '12px', color: '#94a3b8', marginBottom: '4px' }}>准确率趋势</div>
              <div style={{ display: 'flex', gap: '2px', alignItems: 'flex-end', height: '40px' }}>
                {metrics.accuracy_trend.map((acc, i) => (
                  <div
                    key={i}
                    style={{
                      flex: 1,
                      height: `${acc * 100}%`,
                      background: acc >= 0.7 ? '#22c55e' : acc >= 0.4 ? '#f59e0b' : '#ef4444',
                      borderRadius: '2px 2px 0 0',
                      minHeight: '4px',
                    }}
                    title={`${(acc * 100).toFixed(0)}%`}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* XP Card */}
      <div className={styles.xpCard}>
        <div className={styles.xpHeader}>
          <div className={styles.xpLevel}>
            <span className={styles.xpLevelNum}>Lv.{xp.level}</span>
            <span className={styles.xpLabel}>{xp.levelTitle}</span>
          </div>
          <span className={styles.xpTotal}>⭐ {xp.totalXp} XP</span>
        </div>
        <div className={styles.xpBar}>
          <div
            className={styles.xpFill}
            style={{ width: `${xp.progressPct}%` }}
          />
        </div>
        <div className={styles.xpMeta}>
          <span className={styles.xpNext}>距下一级还需 {xp.xpToNextLevel} XP</span>
          <span className={styles.xpToday}>今日 +{xp.todayXp} XP</span>
        </div>
      </div>

      {/* Suggested Actions */}
      <div className={styles.suggestCard}>
        <div className={styles.suggestTitle}>💡 建议下一步</div>
        <div className={styles.suggestList}>
          <button
            className={styles.suggestItem}
            onClick={() => navigate('/achievements')}
          >
            <span className={styles.suggestEmoji}>🏅</span>
            <span className={styles.suggestText}>查看成就徽章</span>
            <span className={styles.suggestArrow}>→</span>
          </button>
          <button
            className={styles.suggestItem}
            onClick={() => navigate('/mistakes')}
          >
            <span className={styles.suggestEmoji}>📖</span>
            <span className={styles.suggestText}>复习错题本</span>
            <span className={styles.suggestArrow}>→</span>
          </button>
          <button
            className={styles.suggestItem}
            onClick={() => navigate('/')}
          >
            <span className={styles.suggestEmoji}>🎯</span>
            <span className={styles.suggestText}>开始新练习</span>
            <span className={styles.suggestArrow}>→</span>
          </button>
        </div>
      </div>
    </div>
  );
}
