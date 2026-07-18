import { useEffect, useMemo } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { useSceneStore } from '@/stores/useSceneStore';
import { sceneApi } from '@/services/sceneApi';
import { usePracticeStore } from '@/stores/usePracticeStore';
import { useUserStore } from '@/stores/useUserStore';
import { LEVEL_INFO } from '@/utils/constants';
import { ChatWindow } from '@/components/chat/ChatWindow';
import { InputArea } from '@/components/input/InputArea';
import { SceneProgressBar } from '@/components/scene/SceneProgressBar';
import { SceneHintBar } from '@/components/scene/SceneHintBar';
import { SceneCompleteCard } from '@/components/feedback/SceneCompleteCard';
import { ScoreCard } from '@/components/feedback/ScoreCard';
import { XpToast } from '@/components/feedback/XpToast';
import { LoadingSpinner } from '@/components/shared/LoadingSpinner';
import styles from './PracticePage.module.css';

export function PracticePage() {
  const { sceneId } = useParams<{ sceneId: string }>();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { scenes, currentScene, fetchScene, clearCurrentScene } = useSceneStore();
  const {
    messages, choices, mode, isProcessing, currentStep, sceneComplete,
    startSession, sendMessage, sendChoice, endSession, reset,
    showScoreCard, lastScore, lastEncouragementCn, lastEncouragementEn,
    lastGrammarScore, lastVocabScore, lastFluencyScore,
    lastXpGained, lastLevelUp, dismissScoreCard,
    showXpToast, xpToastMessage,
    sceneTheme, sceneGoal, vocabHints, patternHints,
    connectionStatus,
  } = usePracticeStore();
  const { userBasic } = useUserStore();

  const sceneMeta = useMemo(
    () => currentScene || scenes.find((s) => s.sceneId === sceneId) || null,
    [currentScene, scenes, sceneId],
  );

  useEffect(() => {
    if (!sceneId) return;
    if (sceneId === 'custom') {
      const desc = searchParams.get('desc') || '';
      if (desc) {
        sceneApi.createCustomScene(desc)
          .then((result) => navigate(`/practice/${result.sceneId}`, { replace: true }))
          .catch(() => navigate('/', { replace: true }));
      } else {
        navigate('/', { replace: true });
      }
      return;
    }

    // REST metadata + WS session in parallel — don't wait for fetch before connecting
    fetchScene(sceneId);
    startSession(sceneId);

    return () => {
      endSession();
      clearCurrentScene();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sceneId]);

  const completedSteps = useMemo(() => {
    const progression = currentScene?.progression || [];
    const currentIdx = progression.findIndex(s => s.id === currentStep);
    if (currentIdx <= 0) return [];
    return progression.slice(0, currentIdx).map(s => s.id);
  }, [currentScene, currentStep]);

  const maxWords = userBasic ? LEVEL_INFO[userBasic.currentLevel]?.maxWords : undefined;

  const readyToShow = sceneMeta || messages.length > 0 || connectionStatus === 'connected';

  if (!readyToShow) {
    return <LoadingSpinner />;
  }

  const displayName = currentScene?.name || sceneMeta?.name || sceneId || 'Practice';
  const displayLevel = currentScene?.level || sceneMeta?.level || 'L1';
  const progression = currentScene?.progression || [];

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
      <XpToast xp={lastXpGained} message={xpToastMessage} visible={showXpToast} />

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
        <h1 className={styles.title}>{displayName}</h1>
        <span className={styles.levelBadge}>{displayLevel}</span>
      </header>

      {progression.length > 0 && (
        <SceneProgressBar
          steps={progression.map(s => ({ id: s.id, label: s.id }))}
          currentStepId={currentStep}
          completedSteps={completedSteps}
        />
      )}

      <SceneHintBar
        goal={sceneGoal || currentScene?.goal || sceneMeta?.goal || ''}
        mode={mode}
        vocabHints={vocabHints.length > 0 ? vocabHints : (currentScene?.requiredWords || [])}
        patternHints={patternHints.length > 0 ? patternHints : (currentScene?.requiredPatterns || [])}
      />

      <ChatWindow messages={messages} isProcessing={isProcessing} />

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
