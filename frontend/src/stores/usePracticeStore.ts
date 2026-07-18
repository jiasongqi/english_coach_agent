import { create } from 'zustand';
import type {
  ChatMessage, ChoiceOption, InputMode, WsServerMessage, SceneThemeData,
} from '@/types';
import { wsClient } from '@/services/wsClient';

type ConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'error';

interface PracticeState {
  sessionId: string | null;
  messages: ChatMessage[];
  currentStep: string;
  sceneComplete: boolean;
  mode: InputMode;
  choices: ChoiceOption[] | null;
  isProcessing: boolean;
  lastImprovement: string | null;
  connectionStatus: ConnectionStatus;
  consecutiveFail: number;
  /** id of the ChatMessage currently receiving coach_reply_delta chunks, if any. */
  streamingMessageId: string | null;

  // Gamification
  totalXp: number;
  level: number;
  showScoreCard: boolean;
  lastScore: number;
  lastEncouragementCn: string;
  lastEncouragementEn: string;
  lastGrammarScore: number;
  lastVocabScore: number;
  lastFluencyScore: number;
  lastXpGained: number;
  lastLevelUp: boolean;
  showXpToast: boolean;
  xpToastMessage: string;
  sceneTheme: SceneThemeData | null;
  sceneGoal: string;
  vocabHints: string[];
  patternHints: string[];

  // Evaluation details for FeedbackCard
  lastMistakes: string[];
  lastTranslationTone: boolean;
  lastUserText: string;
  lastPass: boolean;
  showFeedback: boolean;

  startSession: (sceneId: string) => void;
  sendMessage: (text: string) => void;
  sendChoice: (choice: ChoiceOption) => void;
  endSession: () => void;
  dismissScoreCard: () => void;
  _handleWsMessage: (msg: WsServerMessage) => void;
  _addMessage: (msg: Omit<ChatMessage, 'id' | 'timestamp'>) => string;
  reset: () => void;
}

let msgIdCounter = 0;
function genId(): string {
  return `msg_${Date.now()}_${++msgIdCounter}`;
}

const initialState = {
  sessionId: null,
  messages: [] as ChatMessage[],
  currentStep: '',
  sceneComplete: false,
  mode: 'choice' as InputMode,
  choices: null as ChoiceOption[] | null,
  isProcessing: false,
  lastImprovement: null as string | null,
  connectionStatus: 'disconnected' as ConnectionStatus,
  consecutiveFail: 0,
  streamingMessageId: null as string | null,
  // Gamification
  totalXp: 0,
  level: 1,
  showScoreCard: false,
  lastScore: 0,
  lastEncouragementCn: '',
  lastEncouragementEn: '',
  lastGrammarScore: 0,
  lastVocabScore: 0,
  lastFluencyScore: 0,
  lastXpGained: 0,
  lastLevelUp: false,
  showXpToast: false,
  xpToastMessage: '',
  sceneTheme: null as SceneThemeData | null,
  sceneGoal: '',
  vocabHints: [] as string[],
  patternHints: [] as string[],
  // Evaluation details
  lastMistakes: [] as string[],
  lastTranslationTone: false,
  lastUserText: '',
  lastPass: false,
  showFeedback: false,
};

export const usePracticeStore = create<PracticeState>((set, get) => ({
  ...initialState,

  startSession: (sceneId) => {
    set({ ...initialState, connectionStatus: 'connecting' });

    wsClient.connect((msg) => {
      get()._handleWsMessage(msg);
    });

    wsClient.send({ type: 'start', sceneId });
  },

  sendMessage: (text) => {
    const { isProcessing } = get();
    if (isProcessing || !text.trim()) return;

    get()._addMessage({ role: 'user', text });
    set({ isProcessing: true, choices: null, showFeedback: false, streamingMessageId: null });
    wsClient.send({ type: 'user_input', text });
  },

  sendChoice: (choice) => {
    const { isProcessing } = get();
    if (isProcessing) return;

    get()._addMessage({ role: 'user', text: choice.text });
    set({ isProcessing: true, choices: null, showFeedback: false, streamingMessageId: null });
    wsClient.send({ type: 'user_choice', choice: choice.label, text: choice.text });
  },

  endSession: () => {
    wsClient.send({ type: 'end' });
    wsClient.disconnect();
    set({ connectionStatus: 'disconnected' });
  },

  dismissScoreCard: () => {
    set({ showScoreCard: false });
  },

  _handleWsMessage: (msg) => {
    switch (msg.type) {
      case 'session_ready':
      case 'session_started':
        if (msg.type === 'session_ready') {
          get()._addMessage({
            role: 'coach',
            text: msg.text,
            choices: msg.choices ?? undefined,
          });
          set({
            sessionId: msg.sessionId,
            mode: msg.mode === 'choice' ? 'choice' : 'free',
            sceneGoal: msg.goal || '',
            vocabHints: msg.vocabHints || [],
            patternHints: msg.patternHints || [],
            choices: msg.choices,
            currentStep: msg.metadata.currentStep,
            sceneComplete: msg.metadata.sceneComplete,
            lastImprovement: msg.metadata.improvementPoint,
            isProcessing: false,
            consecutiveFail: msg.metadata.consecutiveFail,
            connectionStatus: 'connected',
          });
          break;
        }
        set({
          sessionId: msg.sessionId,
          mode: msg.mode === 'choice' ? 'choice' : 'free',
          sceneGoal: msg.goal || '',
          vocabHints: msg.vocabHints || [],
          patternHints: msg.patternHints || [],
          connectionStatus: 'connected',
        });
        break;

      case 'coach_reply':
        get()._addMessage({
          role: 'coach',
          text: msg.text,
          choices: msg.choices ?? undefined,
        });
        set({
          choices: msg.choices,
          currentStep: msg.metadata.currentStep,
          sceneComplete: msg.metadata.sceneComplete,
          lastImprovement: msg.metadata.improvementPoint,
          isProcessing: false,
          consecutiveFail: msg.metadata.consecutiveFail,
        });
        break;

      case 'evaluation': {
        // Store evaluation details for FeedbackCard — show immediately on pass/fail.
        // Keep isProcessing true until coach_reply / coach_reply_done / scene_completed
        // so choice mode does not flash an empty "loading options" state with no
        // next A/B/C yet (and so we do not spin forever when the scene just ended).
        const { messages: evalMsgs } = get();
        const lastUserMsgIdx = [...evalMsgs].reverse().findIndex(m => m.role === 'user');
        const userText = lastUserMsgIdx >= 0 ? evalMsgs[evalMsgs.length - 1 - lastUserMsgIdx].text : '';
        if (lastUserMsgIdx >= 0) {
          const idx = evalMsgs.length - 1 - lastUserMsgIdx;
          const updated = [...evalMsgs];
          updated[idx] = {
            ...updated[idx],
            evaluation: {
              pass: msg.pass,
              improvementPoint: msg.improvementPoint ?? undefined,
              mistakes: msg.mistakes || [],
              grammarScore: msg.grammarScore,
              vocabScore: msg.vocabScore,
              fluencyScore: msg.fluencyScore,
              translationTone: msg.translationTone || false,
            },
          };
          set({ messages: updated });
        }
        set({
          lastMistakes: msg.mistakes || [],
          lastTranslationTone: msg.translationTone || false,
          lastUserText: userText,
          lastPass: msg.pass,
          lastImprovement: msg.improvementPoint ?? get().lastImprovement,
          lastGrammarScore: msg.grammarScore,
          lastVocabScore: msg.vocabScore,
          lastFluencyScore: msg.fluencyScore,
          showFeedback: true,
        });
        break;
      }

      case 'scene_completed': {
        get()._addMessage({
          role: 'coach',
          text: msg.text,
        });
        set({
          sceneComplete: true,
          choices: null,
          isProcessing: false,
          streamingMessageId: null,
          currentStep: msg.metadata.currentStep,
          lastImprovement: msg.metadata.improvementPoint,
          consecutiveFail: msg.metadata.consecutiveFail,
        });
        break;
      }

      case 'coach_reply_delta': {
        const { streamingMessageId } = get();
        if (streamingMessageId == null) {
          // First chunk — create the bubble now. Free mode can hide the typing
          // indicator; choice mode keeps isProcessing until choices arrive.
          const id = get()._addMessage({ role: 'coach', text: msg.textChunk, isStreaming: true });
          set({
            streamingMessageId: id,
            isProcessing: get().mode === 'choice',
          });
        } else {
          set((state) => ({
            messages: state.messages.map((m) =>
              m.id === streamingMessageId ? { ...m, text: m.text + msg.textChunk } : m
            ),
          }));
        }
        break;
      }

      case 'coach_reply_done': {
        const { streamingMessageId } = get();
        set((state) => ({
          messages: streamingMessageId == null
            ? state.messages
            : state.messages.map((m) =>
                m.id === streamingMessageId ? { ...m, isStreaming: false } : m
              ),
          streamingMessageId: null,
          choices: msg.choices,
          currentStep: msg.metadata.currentStep,
          sceneComplete: msg.metadata.sceneComplete,
          lastImprovement: msg.metadata.improvementPoint,
          isProcessing: false,
          consecutiveFail: msg.metadata.consecutiveFail,
        }));
        break;
      }

      case 'error':
        get()._addMessage({
          role: 'system',
          text: msg.message,
        });
        set({ isProcessing: false, streamingMessageId: null });
        break;

      case 'processing':
        // keep isProcessing true — backend is working on LLM
        break;

      case 'disconnected':
        set({ connectionStatus: 'disconnected', isProcessing: false });
        break;

      case 'session_ended':
        wsClient.disconnect();
        set({ connectionStatus: 'disconnected', isProcessing: false });
        break;

      // Connection lifecycle
      case 'connected':
        set({ connectionStatus: 'connected' });
        break;

      case 'reconnecting':
        set({ connectionStatus: 'connecting' });
        break;

      case 'scene_matched':
        if (msg.theme) {
          set({ sceneTheme: msg.theme });
        }
        break;

      // ---- Gamification messages ----

      case 'xp_granted':
        set({
          totalXp: msg.newTotal,
          level: msg.levelUp ? (msg.newLevel ?? get().level) : get().level,
          lastXpGained: msg.xp,
          lastLevelUp: msg.levelUp,
          showXpToast: true,
          xpToastMessage: msg.encouragementCn,
        });
        break;

      case 'turn_score':
        set({
          lastScore: msg.score,
          lastEncouragementCn: msg.encouragementCn,
          lastEncouragementEn: msg.encouragementEn,
          lastGrammarScore: msg.grammarScore,
          lastVocabScore: msg.vocabScore,
          lastFluencyScore: msg.fluencyScore,
          showScoreCard: get().mode !== 'choice',
        });
        break;

      case 'achievement_unlocked':
        // Achievement notification will be handled by a future toast system
        console.log('Achievement unlocked:', msg.achievements);
        break;

      case 'notebook_added':
        console.log('Added to notebook:', msg.sentence);
        break;
    }
  },

  _addMessage: (msg) => {
    const id = genId();
    set((state) => ({
      messages: [
        ...state.messages,
        { ...msg, id, timestamp: Date.now() },
      ],
    }));
    return id;
  },

  reset: () => {
    wsClient.disconnect();
    set(initialState);
  },
}));
