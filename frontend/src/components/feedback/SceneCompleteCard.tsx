import styles from './SceneCompleteCard.module.css';

interface SceneCompleteCardProps {
  onBack: () => void;
  onRetry: () => void;
}

export function SceneCompleteCard({ onBack, onRetry }: SceneCompleteCardProps) {
  return (
    <div className={styles.overlay}>
      <div className={`${styles.card} animate-scale-in`}>
        <div className={styles.celebration}>🎉</div>
        <h2 className={styles.title}>Scene Complete!</h2>
        <p className={styles.subtitle}>Great job! You finished the dialogue practice.</p>
        <div className={styles.actions}>
          <button className={styles.retryBtn} onClick={onRetry}>
            再练一次
          </button>
          <button className={styles.backBtn} onClick={onBack}>
            返回首页
          </button>
        </div>
      </div>
    </div>
  );
}
