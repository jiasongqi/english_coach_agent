import type { VocabItem } from '@/types';
import styles from './VocabList.module.css';

interface VocabListProps {
  items: VocabItem[];
}

export function VocabList({ items }: VocabListProps) {
  const statusColors: Record<string, string> = {
    mastered: '#4CAF50',
    learning: '#FF9800',
    weak: '#F44336',
  };

  const statusLabels: Record<string, string> = {
    mastered: '已掌握',
    learning: '学习中',
    weak: '薄弱',
  };

  if (items.length === 0) {
    return <p className={styles.empty}>No vocabulary data yet.</p>;
  }

  return (
    <div className={styles.list}>
      {items.map((item) => (
        <div key={item.word} className={styles.item}>
          <div className={styles.wordInfo}>
            <span className={styles.word}>{item.word}</span>
            <span
              className={styles.statusTag}
              style={{ color: statusColors[item.status], background: statusColors[item.status] + '15' }}
            >
              {statusLabels[item.status]}
            </span>
          </div>
          <div className={styles.barContainer}>
            <div className={styles.bar}>
              <div
                className={styles.barFill}
                style={{
                  width: `${Math.round(item.mastery * 100)}%`,
                  background: statusColors[item.status],
                }}
              />
            </div>
            <span className={styles.percent}>{Math.round(item.mastery * 100)}%</span>
          </div>
        </div>
      ))}
    </div>
  );
}
