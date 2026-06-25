import { useEffect, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useSceneStore } from '@/stores/useSceneStore';
import { usePracticeStore } from '@/stores/usePracticeStore';
import { useUserStore } from '@/stores/useUserStore';
import { LEVEL_INFO } from '@/utils/constants';
import { ChatWindow } from '@/components/chat/ChatWindow';
import { InputArea } from '@/components/input/InputArea';
import { SceneProgressBar } from '@/components/scene/SceneProgressBar';
import { ImprovementTip } from '@/components/feedback/ImprovementTip';
import { SceneCompleteCard } from '@/components/feedback/SceneCompleteCard';
import { ScoreCard } from '@/components/feedback/ScoreCard';
import { XpToast } from '@/components/feedback/XpToast';
import { LoadingSpinner } from '@/components/shared/LoadingSpinner';
import styles from './PracticePage.module.css';

export function PracticePage() {
  const { sceneId } = useParams<{ sceneId: string }>();
  const navigate = useNavigate();
  const { currentScene, fetchScene, clearCurrentScene } = useSceneStore();
  const {
    messages, choices, mode, isProcessing, currentStep, sceneComplete,
    lastImprovement, startSession, sendMessage, sendChoice, endSession, reset,
    showScoreCard, lastScore, lastEncouragementCn, lastEncouragementEn,
    lastGrammarScore, lastVocabScore, lastFluencyScore,
    lastXpGained, lastLevelUp, dismissScoreCard,
    showXpToast, xpToastMessage,
    sceneTheme,
  } = usePracticeStore();
  const { userBasic } = useUserStore();

  useEffect(() => {
    if (sceneId) {
      fetchScene(sceneId);
    }
    return () => {
      clearCurrentScene();
    };
  }, [sceneId, fetchScene, clearCurrentScene]);

  useEffect(() => {
    if (currentScene && sceneId) {
      startSession(sceneId);
    }
    return () => {
      endSession();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentScene]);

  const completedSteps = useMemo(() => {
    if (!currentScene) return [];
    const currentIdx = currentScene.progression.findIndex(s => s.id === currentStep);
    if (currentIdx <= 0) return [];
    return currentScene.progression.slice(0, currentIdx).map(s => s.id);
  }, [currentScene, currentStep]);

  const maxWords = userBasic ? LEVEL_INFO[userBasic.currentLevel]?.maxWords : undefined;

  if (!currentScene) {
    return <LoadingSpinner />;
  }

  const handleBack = () => {
    reset();
    navigate('/');
  };

  const handleRetry = () => {
    reset();
    if (sceneId) {
      startSession(sceneId);
    }
  };

  return (
    <div
      className={styles.page}
      style={sceneTheme ? {
        background: sceneTheme.backgroundGradient,
        '--scene-accent': sceneTheme.accentColor,
      } as React.CSSProperties : undefined}
    >
      {/* XP toast */}
      <XpToast xp={lastXpGained} message={xpToastMessage} visible={showXpToast} />

      {/* Score card overlay */}
      <ScoreCard
        score={lastScore}
        encouragementCn={lastEncouragementCn}
        encouragementEn={lastEncouragementEn}
        grammarScore={lastGrammarScore}
        vocabScore={lastVocabScore}
        fluencyScore={lastFluencyScore}
        xp={lastXpGained}
        levelUp={lastLevelUp}
        visible={showScoreCard}
        onClose={dismissScoreCard}
      />
      <header className={styles.header}>
        <button className={styles.backBtn} onClick={handleBack}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M19 12H5" />
            <polyline points="12 19 5 12 12 5" />
          </svg>
        </button>
        <h1 className={styles.title}>{currentScene.name}</h1>
        <span className={styles.levelBadge}>{currentScene.level}</span>
      </header>

      <SceneProgressBar
        steps={currentScene.progression.map(s => ({ id: s.id, label: s.id }))}
        currentStepId={currentStep}
        completedSteps={completedSteps}
      />

      <ChatWindow messages={messages} isProcessing={isProcessing} />

      {lastImprovement && !sceneComplete && (
        <ImprovementTip text={lastImprovement} />
      )}

      {!sceneComplete && (
        <InputArea
          mode={mode}
          choices={choices}
          onChoice={sendChoice}
          onText={sendMessage}
          disabled={isProcessing}
          maxWords={maxWords}
        />
      )}

      {sceneComplete && (
        <SceneCompleteCard onBack={handleBack} onRetry={handleRetry} />
      )}
    </div>
  );
}
