import { useUserStore } from '@/stores/useUserStore';
import { useSettingsStore } from '@/stores/useSettingsStore';
import { LEVEL_INFO } from '@/utils/constants';
import styles from './SettingsPage.module.css';

export function SettingsPage() {
  const { userBasic } = useUserStore();
  const { ttsEnabled, ttsSpeed, setTtsEnabled, setTtsSpeed } = useSettingsStore();

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}>设置</h1>
      </header>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>个人信息</h2>
        <div className={styles.card}>
          <div className={styles.row}>
            <span className={styles.label}>当前等级</span>
            <span className={styles.value}>
              {userBasic?.currentLevel || 'L1'} - {LEVEL_INFO[userBasic?.currentLevel || 'L1']?.description}
            </span>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>连续学习</span>
            <span className={styles.value}>{userBasic?.streakDays || 0} 天</span>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>累计练习</span>
            <span className={styles.value}>{userBasic?.totalPracticeMinutes || 0} 分钟</span>
          </div>
        </div>
      </section>

      <section className={styles.section}>
        <h2 className={styles.sectionTitle}>语音设置</h2>
        <div className={styles.card}>
          <div className={styles.row}>
            <span className={styles.label}>语音朗读</span>
            <label className={styles.toggle}>
              <input
                type="checkbox"
                checked={ttsEnabled}
                onChange={(e) => setTtsEnabled(e.target.checked)}
              />
              <span className={styles.toggleSlider} />
            </label>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>语速</span>
            <div className={styles.sliderContainer}>
              <input
                type="range"
                min="0.5"
                max="2"
                step="0.1"
                value={ttsSpeed}
                onChange={(e) => setTtsSpeed(parseFloat(e.target.value))}
                className={styles.slider}
                disabled={!ttsEnabled}
              />
              <span className={styles.sliderValue}>{ttsSpeed.toFixed(1)}x</span>
            </div>
          </div>
        </div>
      </section>

      <section className={styles.section}>
        <div className={styles.about}>
          <p className={styles.aboutTitle}>English Coach Tina</p>
          <p className={styles.aboutVersion}>v0.1.0 (MVP)</p>
          <p className={styles.aboutDesc}>AI-powered English speaking coach for beginner learners.</p>
        </div>
      </section>
    </div>
  );
}
