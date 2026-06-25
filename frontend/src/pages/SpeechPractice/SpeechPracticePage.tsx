import { useState, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import type { ChatMessage } from '@/types';
import { ChatWindow } from '@/components/chat/ChatWindow';
import { SpeechInput } from '@/components/input/SpeechInput';
import styles from './SpeechPracticePage.module.css';

let msgId = 0;
function newMsg(role: ChatMessage['role'], text: string): ChatMessage {
  return { id: `speech_${Date.now()}_${++msgId}`, role, text, timestamp: Date.now() };
}

/** Simple mock coach replies to keep the conversation flowing */
const COACH_PROMPTS = [
  "Hi there! Welcome to English Coach. Let's practice together. What would you like to talk about?",
  "Great job! Your pronunciation is getting better. Can you tell me about your day?",
  "That's interesting! Try to use more descriptive words. What's your favorite food?",
  "Nice! Now let's try a longer sentence. Describe your hometown in one sentence.",
  "Excellent work! You're doing great. What do you like to do on weekends?",
  "Good effort! Let's practice ordering food. Imagine you're at a restaurant — what would you say?",
  "Well done! Try asking me a question in English. What would you like to know?",
  "Perfect! Your confidence is improving. Tell me about a movie you watched recently.",
  "That was clear and natural! Can you describe the weather today?",
  "Great sentence! Let's try something harder. If you could travel anywhere, where would you go?",
];

type InputMode = 'voice' | 'text';

export function SpeechPracticePage() {
  const navigate = useNavigate();
  const [messages, setMessages] = useState<ChatMessage[]>(() => [
    newMsg('coach', COACH_PROMPTS[0]),
  ]);
  const [isProcessing, setIsProcessing] = useState(false);
  const [inputMode, setInputMode] = useState<InputMode>('voice');
  const promptIdx = useRef(1);

  const addCoachReply = useCallback(() => {
    setIsProcessing(true);
    const delay = 600 + Math.random() * 800;
    setTimeout(() => {
      const text = COACH_PROMPTS[promptIdx.current % COACH_PROMPTS.length];
      promptIdx.current += 1;
      setMessages((prev) => [...prev, newMsg('coach', text)]);
      setIsProcessing(false);
    }, delay);
  }, []);

  const handleSend = useCallback((text: string) => {
    setMessages((prev) => [...prev, newMsg('user', text)]);
    addCoachReply();
  }, [addCoachReply]);

  const handleBack = () => navigate('/');

  // Simple text input inline (reuse the speech input or fallback)
  const [textDraft, setTextDraft] = useState('');
  const handleTextSend = () => {
    const trimmed = textDraft.trim();
    if (!trimmed) return;
    handleSend(trimmed);
    setTextDraft('');
  };
  const handleTextKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleTextSend();
    }
  };

  return (
    <div className={styles.page}>
      {/* Header */}
      <header className={styles.header}>
        <button className={styles.backBtn} onClick={handleBack}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M19 12H5" />
            <polyline points="12 19 5 12 12 5" />
          </svg>
        </button>
        <h1 className={styles.title}>语音对话练习</h1>
        <div className={styles.modeToggle}>
          <button
            className={`${styles.toggleBtn} ${inputMode === 'voice' ? styles.toggleActive : ''}`}
            onClick={() => setInputMode('voice')}
          >
            🎤
          </button>
          <button
            className={`${styles.toggleBtn} ${inputMode === 'text' ? styles.toggleActive : ''}`}
            onClick={() => setInputMode('text')}
          >
            ⌨️
          </button>
        </div>
      </header>

      {/* Chat area */}
      <ChatWindow messages={messages} isProcessing={isProcessing} />

      {/* Input area */}
      {inputMode === 'voice' ? (
        <SpeechInput onSend={handleSend} disabled={isProcessing} />
      ) : (
        <div className={styles.textInputArea}>
          <div className={styles.textInputRow}>
            <textarea
              className={styles.textarea}
              value={textDraft}
              onChange={(e) => setTextDraft(e.target.value)}
              onKeyDown={handleTextKeyDown}
              placeholder="Type your answer in English..."
              disabled={isProcessing}
              rows={1}
            />
            <button
              className={styles.sendBtn}
              onClick={handleTextSend}
              disabled={isProcessing || !textDraft.trim()}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M22 2L11 13" />
                <path d="M22 2L15 22L11 13L2 9L22 2Z" />
              </svg>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
