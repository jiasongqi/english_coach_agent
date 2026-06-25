import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { MistakesSummary, MistakeEntryItem } from '@/types';
import { mistakeApi } from '@/services/mistakeApi';
import styles from './MistakesPage.module.css';

export default function MistakesPage() {
  const [data, setData] = useState<MistakesSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [expandedScene, setExpandedScene] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    mistakeApi.getAll()
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  const handleMarkMastered = async (entryId: string) => {
    try {
      await mistakeApi.markMastered(entryId);
      // Optimistic update
      setData(prev => {
        if (!prev) return prev;
        return {
          ...prev,
          totalCorrected: prev.totalCorrected + 1,
          entries: prev.entries.map(e =>
            e.id === entryId ? { ...e, corrected: true, correctedAt: new Date().toISOString() } : e
          ),
          scenes: prev.scenes.map(s => {
            const entry = prev.entries.find(e => e.id === entryId);
            if (entry && s.sceneId === entry.sceneId) {
              return { ...s, corrected: Math.min(s.corrected + 1, s.total) };
            }
            return s;
          }),
        };
      });
    } catch {
      // ignore
    }
  };

  const handlePracticeScene = (sceneId: string) => {
    navigate(`/practice/${sceneId}`);
  };

  if (loading) {
    return (
      <div className={styles.page}>
        <div className={styles.loading}>Loading...</div>
      </div>
    );
  }

  if (!data || data.entries.length === 0) {
    return (
      <div className={styles.page}>
        <header className={styles.header}>
          <h1 className={styles.title}>错题本</h1>
        </header>
        <div className={styles.empty}>
          <div className={styles.emptyIcon}>📖</div>
          <div className={styles.emptyTitle}>还没有错题记录</div>
          <div className={styles.emptyDesc}>开始练习后，你的错题会自动记录到这本子里</div>
        </div>
      </div>
    );
  }

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}>错题本</h1>
        <p className={styles.stats}>
          共 {data.totalMistakes} 条 · 已掌握 {data.totalCorrected} 条
        </p>
        <div className={styles.summaryBar}>
          <div
            className={styles.summaryFill}
            style={{ width: `${(data.totalCorrected / data.totalMistakes) * 100}%` }}
          />
        </div>
      </header>

      {/* Scene groups */}
      <div className={styles.sceneList}>
        {data.scenes.map(scene => {
          const entries = data.entries.filter(e => e.sceneId === scene.sceneId);
          const isExpanded = expandedScene === scene.sceneId;

          return (
            <div key={scene.sceneId} className={styles.sceneGroup}>
              <button
                className={styles.sceneHeader}
                onClick={() => setExpandedScene(isExpanded ? null : scene.sceneId)}
              >
                <div className={styles.sceneInfo}>
                  <span className={styles.sceneName}>{scene.sceneName}</span>
                  <span className={styles.sceneStats}>
                    {scene.corrected}/{scene.total} 已掌握
                  </span>
                </div>
                <span className={`${styles.arrow} ${isExpanded ? styles.arrowUp : ''}`}>
                  ›
                </span>
              </button>

              {isExpanded && entries.map(entry => (
                <MistakeCard
                  key={entry.id}
                  entry={entry}
                  onMaster={() => handleMarkMastered(entry.id)}
                  onPractice={() => handlePracticeScene(entry.sceneId)}
                />
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function MistakeCard({
  entry,
  onMaster,
  onPractice,
}: {
  entry: MistakeEntryItem;
  onMaster: () => void;
  onPractice: () => void;
}) {
  return (
    <div className={`${styles.card} ${entry.corrected ? styles.cardCorrected : ''}`}>
      {/* Your answer vs correction */}
      <div className={styles.sentenceSection}>
        <div className={styles.sentenceLabel}>你的回答</div>
        <div className={styles.sentenceWrong}>{entry.userInput}</div>
      </div>
      <div className={styles.sentenceSection}>
        <div className={styles.sentenceLabel}>正确表达</div>
        <div className={styles.sentenceRight}>{entry.correction}</div>
      </div>

      {/* Key words */}
      {entry.keyWords.length > 0 && (
        <div className={styles.wordsRow}>
          {entry.keyWords.map(w => (
            <span key={w} className={styles.wordTag}>{w}</span>
          ))}
        </div>
      )}

      {/* Grammar notes */}
      {entry.grammarNotes && (
        <div className={styles.grammarNote}>💡 {entry.grammarNotes}</div>
      )}

      {/* Actions */}
      <div className={styles.actions}>
        {!entry.corrected && (
          <button className={styles.masterBtn} onClick={onMaster}>
            ✅ 已掌握
          </button>
        )}
        <button className={styles.practiceBtn} onClick={onPractice}>
          🔄 再练一次
        </button>
      </div>
    </div>
  );
}
