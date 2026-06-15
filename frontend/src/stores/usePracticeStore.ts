import { create } from 'zustand';
import type { ChatMessage, ChoiceOption, InputMode, WsServerMessage } from '@/types';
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

  startSession: (sceneId: string) => void;
  sendMessage: (text: string) => void;
  sendChoice: (choice: ChoiceOption) => void;
  endSession: () => void;
  _handleWsMessage: (msg: WsServerMessage) => void;
  _addMessage: (msg: Omit<ChatMessage, 'id' | 'timestamp'>) => void;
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
    set({ isProcessing: true, choices: null });
    wsClient.send({ type: 'user_input', text });
  },

  sendChoice: (choice) => {
    const { isProcessing } = get();
    if (isProcessing) return;

    get()._addMessage({ role: 'user', text: choice.text });
    set({ isProcessing: true, choices: null });
    wsClient.send({ type: 'user_choice', choice: choice.label, text: choice.text });
  },

  endSession: () => {
    wsClient.send({ type: 'end' });
    wsClient.disconnect();
    set({ connectionStatus: 'disconnected' });
  },

  _handleWsMessage: (msg) => {
    switch (msg.type) {
      case 'session_started':
        set({
          sessionId: msg.sessionId,
          mode: msg.mode,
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
        // Update last user message with evaluation info
        const { messages } = get();
        const lastUserMsgIdx = [...messages].reverse().findIndex(m => m.role === 'user');
        if (lastUserMsgIdx >= 0) {
          const idx = messages.length - 1 - lastUserMsgIdx;
          const updated = [...messages];
          updated[idx] = {
            ...updated[idx],
            evaluation: {
              pass: msg.pass,
              improvementPoint: undefined,
            },
          };
          set({ messages: updated });
        }
        break;
      }

      case 'error':
        get()._addMessage({
          role: 'system',
          text: msg.message,
        });
        set({ isProcessing: false });
        break;

      case 'session_ended':
        wsClient.disconnect();
        set({ connectionStatus: 'disconnected' });
        break;
    }
  },

  _addMessage: (msg) => {
    set((state) => ({
      messages: [
        ...state.messages,
        { ...msg, id: genId(), timestamp: Date.now() },
      ],
    }));
  },

  reset: () => {
    wsClient.disconnect();
    set(initialState);
  },
}));
