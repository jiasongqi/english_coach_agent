import type { SceneSummary } from '@/types';
import styles from './SceneCard.module.css';

interface SceneCardProps {
  scene: SceneSummary;
  onStart: (sceneId: string) => void;
}

export function SceneCard({ scene, onStart }: SceneCardProps) {
  return (
    <div className={styles.card}>
      <div className={styles.iconSection}>
        <span className={styles.icon}>{scene.icon}</span>
        <span className={styles.level}>{scene.level}</span>
      </div>
      <div className={styles.info}>
        <h3 className={styles.name}>{scene.name}</h3>
        <p className={styles.goal}>{scene.goal}</p>
        {scene.progress > 0 && (
          <div className={styles.progressSection}>
            <div className={styles.progressBar}>
              <div className={styles.progressFill} style={{ width: `${scene.progress}%` }} />
            </div>
            <span className={styles.progressText}>{scene.progress}%</span>
          </div>
        )}
      </div>
      <button className={styles.startBtn} onClick={() => onStart(scene.sceneId)}>
        {scene.progress > 0 ? '继续' : '开始'}
      </button>
    </div>
  );
}
