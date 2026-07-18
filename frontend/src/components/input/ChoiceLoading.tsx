import styles from './ChoiceLoading.module.css';

export function ChoiceLoading() {
  return (
    <div className={styles.panel}>
      <p className={styles.hint}>正在准备 A / B / C 选项…</p>
      <div className={styles.skeleton} />
      <div className={styles.skeleton} />
      <div className={styles.skeleton} />
    </div>
  );
}
