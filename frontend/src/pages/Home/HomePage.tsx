import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSceneStore } from '@/stores/useSceneStore';
import { useUserStore } from '@/stores/useUserStore';
import { sceneApi } from '@/services/sceneApi';
import { SceneCard } from '@/components/scene/SceneCard';
import { StreakBadge } from '@/components/progress/StreakBadge';
import { XpProgressBar } from '@/components/feedback/XpProgressBar';
import { xpApi } from '@/services/xpApi';
import { apiGet } from '@/services/apiClient';
import { wsClient } from '@/services/wsClient';
import { ensureAuth } from '@/services/authApi';
import type { XpInfo } from '@/types';
import { LoadingSpinner } from '@/components/shared/LoadingSpinner';
import styles from './HomePage.module.css';

interface DailyTask {
  taskId: string;
  taskType: string;
  titleZh: string;
  descriptionZh: string;
  sceneId: string;
  estimatedMinutes: number;
  completed: boolean;
}

interface DailyTasksResponse {
  date: string;
  tasks: DailyTask[];
  completion: { completed: number; total: number };
}

// ---- Preset Quick Scenes (matched to backend scene IDs) ----
const QUICK_SCENES = [
  {
    sceneId: 'restaurant_l1',
    name: '餐厅点餐',
    icon: '🍔',
    gradient: 'linear-gradient(135deg, #3e2723 0%, #5d4037 100%)',
    accent: '#ffb74d',
    difficulty: 'L1',
    desc: '快餐店点单对话',
  },
  {
    sceneId: 'coffee_shop_l1',
    name: '咖啡店',
    icon: '☕',
    gradient: 'linear-gradient(135deg, #1a1a2e 0%, #0f3460 100%)',
    accent: '#4fc3f7',
    difficulty: 'L1',
    desc: '点一杯咖啡',
  },
  {
    sceneId: 'job_interview_l2',
    name: '英文面试',
    icon: '🎯',
    gradient: 'linear-gradient(135deg, #1a1124 0%, #4a148c 100%)',
    accent: '#ce93d8',
    difficulty: 'L2',
    desc: '面试自信不卡壳',
  },
  {
    sceneId: 'doctor_visit_l2',
    name: '看医生',
    icon: '🏥',
    gradient: 'linear-gradient(135deg, #001a33 0%, #0288d1 100%)',
    accent: '#4fc3f7',
    difficulty: 'L2',
    desc: '描述症状听医嘱',
  },
];

export function HomePage() {
  const navigate = useNavigate();
  const { scenes, isLoading: scenesLoading, fetchSceneList } = useSceneStore();
  const { userBasic, isLoading: userLoading, fetchProfile } = useUserStore();

  const [xpInfo, setXpInfo] = useState<XpInfo | null>(null);
  const [dailyTasks, setDailyTasks] = useState<DailyTasksResponse | null>(null);
  const [isRandomizing, setIsRandomizing] = useState(false);
  const [quickStartSceneId, setQuickStartSceneId] = useState<string | null>(null);
  const [customDesc, setCustomDesc] = useState('');
  const prefetchedRef = useRef(false);

  useEffect(() => {
    fetchSceneList();
    fetchProfile();
    xpApi.getXp().then(setXpInfo).catch(() => {});
    apiGet<DailyTasksResponse>('/api/daily-tasks').then(setDailyTasks).catch(() => {});
    void ensureAuth();
    wsClient.warmConnection();
  }, [fetchSceneList, fetchProfile]);

  // Pre-fetch a random scene on page load so clicking "random" is instant
  useEffect(() => {
    if (prefetchedRef.current) return;
    prefetchedRef.current = true;
    sceneApi.getRandomScene()
      .then((r) => setQuickStartSceneId(r.sceneId))
      .catch(() => {
        // Fallback: pick first scene from grid
        if (scenes.length > 0) setQuickStartSceneId(scenes[0].sceneId);
      });
  }, [scenes]);

  const handleStart = (sceneId: string) => {
    navigate(`/practice/${sceneId}`);
  };

  const handleQuickStart = (sceneId: string) => {
    // Instant jump — no API call needed
    navigate(`/practice/${sceneId}`);
  };

  const handleRandomScene = async () => {
    if (isRandomizing) return;
    setIsRandomizing(true);
    try {
      // Use pre-fetched scene if available, else fetch on the spot
      if (quickStartSceneId) {
        navigate(`/practice/${quickStartSceneId}`);
        // Pre-fetch next random scene for future clicks
        sceneApi.getRandomScene()
          .then((r) => setQuickStartSceneId(r.sceneId))
          .catch(() => {});
      } else {
        const result = await sceneApi.getRandomScene();
        navigate(`/practice/${result.sceneId}`);
      }
    } catch {
      if (scenes.length > 0) {
        navigate(`/practice/${scenes[0].sceneId}`);
      }
    }
    setIsRandomizing(false);
  };

  if (scenesLoading || userLoading) {
    return <LoadingSpinner />;
  }

  return (
    <div className={styles.page}>
      {/* ===== Greeting ===== */}
      <div className={styles.greeting}>
        <div className={styles.avatar}>😎</div>
        <h2 className={styles.hello}>
          Hey, <em>{userBasic?.userId || 'Learner'}</em>
        </h2>
      </div>

      {/* ===== Streak Bar ===== */}
      {userBasic && userBasic.streakDays > 0 && (
        <div className={styles.streak}>
          <StreakBadge days={userBasic.streakDays} />
        </div>
      )}

      {/* ===== Random Challenge Hero ===== */}
      <div className={styles.randomSection}>
        <div className={styles.randomHero} onClick={handleRandomScene}>
          <div className={styles.randomOrb} />
          <div className={styles.randomOrb} />
          <span className={styles.sparkle} style={{ top: '10%', left: '8%' }}>✨</span>
          <span className={styles.sparkle} style={{ top: '20%', right: '10%' }}>💫</span>
          <span className={styles.sparkle} style={{ bottom: '25%', left: '15%' }}>⭐</span>
          <span className={styles.sparkle} style={{ bottom: '15%', right: '12%' }}>🌟</span>
          <div className={styles.diceArea}>
            <span className={styles.dice}>🎲</span>
          </div>
          <div className={styles.rhTitle}>
            {isRandomizing ? '匹配中...' : '随机挑战'}
          </div>
          <div className={styles.rhSub}>
            AI 帮你随机匹配真实场景<br />每次都是新挑战 👆
          </div>
          <div className={styles.rhCtaWrapper}>
            <button className={styles.rhCta}>
              👆 点我开始匹配
            </button>
          </div>
        </div>
      </div>

      {/* ===== Quick Start: 常用场景 (instant, no API call) ===== */}
      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>⚡ 常用场景 · 秒开</h2>
        <div className={styles.quickGrid}>
          {QUICK_SCENES.map((qs) => (
            <button
              key={qs.sceneId}
              className={styles.quickCard}
              style={{
                background: qs.gradient,
                borderColor: qs.accent + '55',
              }}
              onClick={() => handleQuickStart(qs.sceneId)}
            >
              <span className={styles.qcIcon}>{qs.icon}</span>
              <span className={styles.qcName}>{qs.name}</span>
              <span className={styles.qcDifficulty}>{qs.difficulty}</span>
              <span className={styles.qcDesc}>{qs.desc}</span>
            </button>
          ))}
        </div>
      </div>

      {/* ===== Daily Tasks ===== */}
      {dailyTasks && dailyTasks.tasks.length > 0 && (
        <div className={styles.section}>
          <h2 className={styles.sectionTitle}>
            📋 今日任务 · {dailyTasks.completion.completed}/{dailyTasks.completion.total} 完成
          </h2>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {dailyTasks.tasks.slice(0, 4).map((task) => (
              <button
                key={task.taskId}
                onClick={() => task.sceneId && navigate(`/practice/${task.sceneId}`)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '12px',
                  padding: '12px 16px',
                  borderRadius: '12px',
                  border: task.completed
                    ? '1px solid rgba(34, 197, 94, 0.3)'
                    : '1px solid rgba(148, 163, 184, 0.2)',
                  background: task.completed
                    ? 'rgba(34, 197, 94, 0.08)'
                    : 'rgba(30, 41, 59, 0.6)',
                  cursor: task.completed ? 'default' : 'pointer',
                  textAlign: 'left',
                  width: '100%',
                }}
              >
                <span style={{ fontSize: '20px' }}>
                  {task.completed ? '✅' : task.taskType === 'review' ? '🔄' : '🎯'}
                </span>
                <div style={{ flex: 1 }}>
                  <div style={{
                    fontSize: '14px',
                    fontWeight: 600,
                    color: task.completed ? '#86efac' : '#e2e8f0',
                    textDecoration: task.completed ? 'line-through' : 'none',
                  }}>
                    {task.titleZh}
                  </div>
                  <div style={{ fontSize: '12px', color: '#94a3b8', marginTop: '2px' }}>
                    {task.descriptionZh} · ~{task.estimatedMinutes}min
                  </div>
                </div>
                {!task.completed && (
                  <span style={{ color: '#94a3b8', fontSize: '14px' }}>→</span>
                )}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* ===== Scene Grid ===== */}
      <div className={styles.section}>
        <h2 className={styles.sectionTitle}>🔥 痛点场景 · 点击进入</h2>
        <div className={styles.grid}>
          {scenes.map((scene) => (
            <SceneCard key={scene.sceneId} scene={scene} onStart={handleStart} />
          ))}
        </div>
      </div>

      {/* ===== Free Input ===== */}
      <div className={styles.freeCard}>
        <div className={styles.fcLabel}>✨ 自由描述你想练的场景</div>
        <textarea
          className={styles.textarea}
          rows={2}
          placeholder="例：明天要跟美国老板汇报项目进度… / 去医院看医生…"
          value={customDesc}
          onChange={(e) => setCustomDesc(e.target.value)}
        />
        <p className={styles.fcHint}>
          会匹配现有练习场景（餐厅、咖啡店、面试、看病等），描述里带上关键词更准
        </p>
        <div className={styles.hintRow}>
          <button
            className={styles.hintChip}
            onClick={() => setCustomDesc('在星巴克点一杯燕麦拿铁，跟咖啡师聊天')}
          >
            ☕ 咖啡店闲聊
          </button>
          <button
            className={styles.hintChip}
            onClick={() => setCustomDesc('跟外国同事解释项目为什么延期了')}
          >
            💼 解释项目延期
          </button>
          <button
            className={styles.btnGlow}
            style={{ marginLeft: 'auto' }}
            onClick={() => {
              const desc = customDesc.trim();
              if (desc) {
                navigate(`/practice/custom?desc=${encodeURIComponent(desc)}`);
              }
            }}
          >
            开始→
          </button>
        </div>
      </div>

      {/* ===== Voice Practice (hidden — not yet implemented) ===== */}
      {/* <button className={styles.speechCard} onClick={() => navigate('/speech')}>
        ...
      </button> */}

      {/* ===== Stats + XP ===== */}
      {userBasic && (
        <div className={styles.stats}>
          <span className={styles.statItem}>
            📚 已练习 {userBasic.totalPracticeMinutes} 分钟
          </span>
          <span className={styles.statItem}>
            🎯 等级 {userBasic.currentLevel}
          </span>
        </div>
      )}

      {xpInfo && (
        <div className={styles.xpBar}>
          <XpProgressBar
            level={xpInfo.level}
            totalXp={xpInfo.totalXp}
            progressPct={xpInfo.progressPct}
            xpToNextLevel={xpInfo.xpToNextLevel}
          />
        </div>
      )}
    </div>
  );
}
