import { useEffect, useState } from 'react';
import styles from './XpToast.module.css';

interface XpToastProps {
  xp: number;
  message: string;
  visible: boolean;
}

export function XpToast({ xp, message, visible }: XpToastProps) {
  const [show, setShow] = useState(false);

  useEffect(() => {
    if (visible && xp > 0) {
      setShow(true);
      const timer = setTimeout(() => setShow(false), 2500);
      return () => clearTimeout(timer);
    }
    setShow(false);
  }, [visible, xp, message]);

  if (!show) return null;

  return (
    <div className={styles.toast}>
      <span className={styles.icon}>⚡</span>
      <span className={styles.xp}>+{xp}XP</span>
      <span className={styles.msg}>{message}</span>
    </div>
  );
}
