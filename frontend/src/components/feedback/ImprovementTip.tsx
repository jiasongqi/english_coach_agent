import styles from './ImprovementTip.module.css';

interface ImprovementTipProps {
  text: string;
}

export function ImprovementTip({ text }: ImprovementTipProps) {
  if (!text) return null;

  return (
    <div className={`${styles.tip} animate-fade-in`}>
      <span className={styles.icon}>💡</span>
      <span className={styles.text}>{text}</span>
    </div>
  );
}
