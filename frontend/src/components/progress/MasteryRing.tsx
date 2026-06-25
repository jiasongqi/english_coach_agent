import styles from './MasteryRing.module.css';

interface MasteryRingProps {
  value: number; // 0-1
  label: string;
  size?: number;
}

export function MasteryRing({ value, label, size = 100 }: MasteryRingProps) {
  const percentage = Math.round(value * 100);
  const strokeWidth = 6;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (value * circumference);

  return (
    <div className={styles.ring} style={{ width: size, height: size }}>
      <svg width={size} height={size} className={styles.svg}>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--bg3)"
          strokeWidth={strokeWidth}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--color-primary)"
          strokeWidth={strokeWidth}
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          strokeLinecap="round"
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          className={styles.progress}
        />
      </svg>
      <div className={styles.center}>
        <span className={styles.value}>{percentage}%</span>
      </div>
      <span className={styles.label}>{label}</span>
    </div>
  );
}
