import styles from './SceneHintBar.module.css';

interface SceneHintBarProps {
  goal?: string;
  mode: 'choice' | 'free';
  vocabHints: string[];
  patternHints: string[];
}

export function SceneHintBar({ goal, mode, vocabHints, patternHints }: SceneHintBarProps) {
  const cleanWords = vocabHints.filter((w) => w && !w.startsWith('{'));
  const cleanPatterns = patternHints.filter(Boolean);

  return (
    <div className={styles.bar}>
      <div className={styles.modeRow}>
        <span className={styles.modeBadge}>
          {mode === 'choice' ? '🎯 点选模式' : '✍️ 自由输入'}
        </span>
        <span className={styles.modeHint}>
          {mode === 'choice' ? '选 A / B / C 即可，不用打字' : '用英语输入或语音回答'}
        </span>
      </div>
      {goal && <p className={styles.goal}>{goal}</p>}
      {(cleanWords.length > 0 || cleanPatterns.length > 0) && (
        <div className={styles.chips}>
          {cleanPatterns.map((p) => (
            <span key={`p-${p}`} className={styles.chipPattern}>{p}</span>
          ))}
          {cleanWords.map((w) => (
            <span key={`w-${w}`} className={styles.chipWord}>{w}</span>
          ))}
        </div>
      )}
    </div>
  );
}
