import styles from './TypingIndicator.module.css';

export function TypingIndicator() {
  return (
    <div className={`${styles.row} animate-slide-up`}>
      <div className={styles.avatar}>
        <span>👩‍🏫</span>
      </div>
      <div className={styles.bubble}>
        <div className={styles.dots}>
          <span className={styles.dot} />
          <span className={`${styles.dot} ${styles.dot2}`} />
          <span className={`${styles.dot} ${styles.dot3}`} />
        </div>
      </div>
    </div>
  );
}
