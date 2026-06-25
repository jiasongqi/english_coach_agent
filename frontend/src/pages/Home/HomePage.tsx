import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSceneStore } from '@/stores/useSceneStore';
import { useUserStore } from '@/stores/useUserStore';
import { SceneCard } from '@/components/scene/SceneCard';
import { StreakBadge } from '@/components/progress/StreakBadge';
import { LoadingSpinner } from '@/components/shared/LoadingSpinner';
import styles from './HomePage.module.css';

export function HomePage() {
  const navigate = useNavigate();
  const { scenes, isLoading: scenesLoading, fetchSceneList } = useSceneStore();
  const { userBasic, isLoading: userLoading, fetchProfile } = useUserStore();

  useEffect(() => {
    fetchSceneList();
    fetchProfile();
  }, [fetchSceneList, fetchProfile]);

  const handleStart = (sceneId: string) => {
    navigate(`/practice/${sceneId}`);
  };

  if (scenesLoading || userLoading) {
    return <LoadingSpinner />;
  }

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <h1 className={styles.title}>Hi, {userBasic?.userId || 'Learner'}!</h1>
          <p className={styles.subtitle}>Ready to practice English today?</p>
        </div>
        {userBasic && userBasic.streakDays > 0 && (
          <StreakBadge days={userBasic.streakDays} />
        )}
      </header>

      <section className={styles.section}>
        <button className={styles.speechCard} onClick={() => navigate('/speech')}>
          <div className={styles.speechIcon}>🎤</div>
          <div className={styles.speechInfo}>
            <h3 className={styles.speechTitle}>语音对话练习</h3>
            <p className={styles.speechDesc}>用语音和 AI 教练自由对话</p>
          </div>
          <svg className={styles.speechArrow} width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polyline points="9 18 15 12 9 6" />
          </svg>
        </button>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>Practice Scenes</h2>
        <div className={styles.grid}>
          {scenes.map((scene) => (
            <SceneCard key={scene.sceneId} scene={scene} onStart={handleStart} />
          ))}
        </div>
      </section>

      {userBasic && userBasic.totalPracticeMinutes > 0 && (
        <div className={styles.stats}>
          <span className={styles.statItem}>
            📚 已练习 {userBasic.totalPracticeMinutes} 分钟
          </span>
          <span className={styles.statItem}>
            🎯 等级 {userBasic.currentLevel}
          </span>
        </div>
      )}
    </div>
  );
}
