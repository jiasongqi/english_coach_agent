import styles from './FeedbackCard.module.css';

interface FeedbackCardProps {
  userText: string;
  pass: boolean;
  mistakes: string[];
  improvementPoint: string;
  grammarScore: number;
  vocabScore: number;
  fluencyScore: number;
  translationTone?: boolean;
}

const MISTAKE_LABELS: Record<string, string> = {
  missing_article: '缺少冠词',
  wrong_word: '用词不当',
  chinese_input: '输入了中文',
  translation_tone: '翻译腔',
  incomplete: '句子不完整',
  parse_error: '解析错误',
  grammar: '语法错误',
  pattern_error: '句型不对',
};

function ScoreDot({ value, label, color }: { value: number; label: string; color: string }) {
  const pct = Math.round(value * 100);
  return (
    <div className={styles.scoreDot}>
      <svg viewBox="0 0 36 36" className={styles.ring}>
        <path
          className={styles.ringBg}
          d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
          fill="none"
          stroke="#334155"
          strokeWidth="3"
        />
        <path
          className={styles.ringFill}
          d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
          fill="none"
          stroke={color}
          strokeWidth="3"
          strokeDasharray={`${pct}, 100`}
        />
      </svg>
      <span className={styles.scoreValue}>{pct}</span>
      <span className={styles.scoreLabel}>{label}</span>
    </div>
  );
}

export function FeedbackCard({
  userText,
  pass,
  mistakes,
  improvementPoint,
  grammarScore,
  vocabScore,
  fluencyScore,
  translationTone,
}: FeedbackCardProps) {
  if (!userText) return null;

  return (
    <div className={`${styles.card} ${pass ? styles.cardPass : styles.cardFail}`}>
      {/* Header: pass/fail indicator */}
      <div className={styles.header}>
        <span className={styles.statusIcon}>{pass ? '✅' : '❌'}</span>
        <span className={styles.statusText}>
          {pass ? 'Great job!' : 'Let\'s improve this'}
        </span>
      </div>

      {/* User's original text */}
      <div className={styles.userTextSection}>
        <span className={styles.label}>Your answer:</span>
        <span className={`${styles.userText} ${pass ? styles.textPass : styles.textFail}`}>
          "{userText}"
        </span>
      </div>

      {/* Error badges */}
      {mistakes.length > 0 && (
        <div className={styles.mistakes}>
          {mistakes.map((m, i) => (
            <span key={i} className={styles.mistakeBadge}>
              {MISTAKE_LABELS[m] || m}
            </span>
          ))}
          {translationTone && (
            <span className={`${styles.mistakeBadge} ${styles.translationBadge}`}>
              翻译腔
            </span>
          )}
        </div>
      )}

      {/* Improvement suggestion — the key UX element */}
      {improvementPoint && (
        <div className={styles.correction}>
          <div className={styles.correctionHeader}>
            <span className={styles.correctionIcon}>💡</span>
            <span className={styles.correctionTitle}>Try this instead:</span>
          </div>
          <div className={styles.correctionText}>
            {improvementPoint}
          </div>
        </div>
      )}

      {/* Score breakdown */}
      <div className={styles.scores}>
        <ScoreDot value={grammarScore} label="Grammar" color="#22c55e" />
        <ScoreDot value={vocabScore} label="Vocab" color="#3b82f6" />
        <ScoreDot value={fluencyScore} label="Fluency" color="#f59e0b" />
      </div>
    </div>
  );
}
