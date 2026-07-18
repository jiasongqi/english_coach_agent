import styles from './InlineTurnFeedback.module.css';

interface InlineTurnFeedbackProps {
  pass: boolean;
  improvementPoint?: string;
  mistakes?: string[];
}

const MISTAKE_LABELS: Record<string, string> = {
  pattern_error: '句型不对',
  grammar: '语法错误',
  wrong_word: '用词不当',
};

export function InlineTurnFeedback({ pass, improvementPoint, mistakes = [] }: InlineTurnFeedbackProps) {
  return (
    <div className={`${styles.feedback} ${pass ? styles.pass : styles.fail}`}>
      <span className={styles.icon}>{pass ? '✅' : '❌'}</span>
      <div className={styles.body}>
        <span className={styles.label}>{pass ? 'Correct!' : 'Not quite'}</span>
        {!pass && mistakes.length > 0 && (
          <span className={styles.mistake}>
            {MISTAKE_LABELS[mistakes[0]] || mistakes[0]}
          </span>
        )}
        {!pass && improvementPoint && (
          <p className={styles.tip}>{improvementPoint}</p>
        )}
      </div>
    </div>
  );
}
