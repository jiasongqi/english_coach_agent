import { useEffect, useState } from 'react';
import styles from './ScoreCard.module.css';

interface ScoreCardProps {
  score: number;
  encouragementCn: string;
  encouragementEn: string;
  grammarScore: number;
  vocabScore: number;
  fluencyScore: number;
  xp: number;
  levelUp: boolean;
  visible: boolean;
  onClose: () => void;
}

export function ScoreCard({
  score,
  encouragementCn,
  encouragementEn,
  grammarScore,
  vocabScore,
  fluencyScore,
  xp,
  levelUp,
  visible,
  onClose,
}: ScoreCardProps) {
  const [animate, setAnimate] = useState(false);
  const [displayScore, setDisplayScore] = useState(0);

  useEffect(() => {
    if (visible) {
      setAnimate(true);
      // Animate score counting up
      let current = 0;
      const step = Math.max(1, Math.floor(score / 30));
      const timer = setInterval(() => {
        current += step;
        if (current >= score) {
          setDisplayScore(score);
          clearInterval(timer);
        } else {
          setDisplayScore(current);
        }
      }, 30);
      return () => clearInterval(timer);
    } else {
      setAnimate(false);
      setDisplayScore(0);
    }
  }, [visible, score]);

  if (!visible) return null;

  const getScoreColor = (s: number) => {
    if (s >= 90) return '#22C55E';
    if (s >= 80) return '#4A7BF7';
    if (s >= 70) return '#F59E0B';
    return '#F97316';
  };

  const scoreColor = getScoreColor(score);

  return (
    <div className={`${styles.overlay} ${animate ? styles.visible : ''}`} onClick={onClose}>
      <div className={`${styles.card} ${animate ? styles.popIn : ''}`} onClick={e => e.stopPropagation()}>
        {/* Score circle */}
        <div className={styles.scoreCircle}>
          <svg width="120" height="120" viewBox="0 0 120 120">
            <circle
              cx="60" cy="60" r="52"
              fill="none"
              stroke="var(--bg-page)"
              strokeWidth="8"
            />
            <circle
              cx="60" cy="60" r="52"
              fill="none"
              stroke={scoreColor}
              strokeWidth="8"
              strokeLinecap="round"
              strokeDasharray={`${(score / 100) * 327} 327`}
              transform="rotate(-90 60 60)"
              style={{ transition: 'stroke-dasharray 1s ease-out', strokeDashoffset: 0 }}
            />
          </svg>
          <div className={styles.scoreNumber} style={{ color: scoreColor }}>
            {displayScore}
          </div>
        </div>

        {/* Encouragement text */}
        <div className={styles.encouragementCn}>{encouragementCn}</div>
        <div className={styles.encouragementEn}>{encouragementEn}</div>

        {/* Detail scores */}
        <div className={styles.detailRow}>
          <DetailBar label="语法" score={grammarScore} />
          <DetailBar label="词汇" score={vocabScore} />
          <DetailBar label="流利" score={fluencyScore} />
        </div>

        {/* XP gained */}
        <div className={styles.xpRow}>
          <span className={styles.xpIcon}>⚡</span>
          <span className={styles.xpText}>+{xp} XP</span>
          {levelUp && <span className={styles.levelUp}>升级啦! 🎉</span>}
        </div>

        <button className={styles.continueBtn} onClick={onClose}>
          继续
        </button>
      </div>
    </div>
  );
}

function DetailBar({ label, score }: { label: string; score: number }) {
  const pct = Math.round(score * 100);
  const color = pct >= 80 ? '#22C55E' : pct >= 60 ? '#F59E0B' : '#EF4444';
  return (
    <div className={styles.detailBar}>
      <div className={styles.detailLabel}>{label}</div>
      <div className={styles.detailTrack}>
        <div
          className={styles.detailFill}
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
      <div className={styles.detailValue}>{pct}%</div>
    </div>
  );
}
