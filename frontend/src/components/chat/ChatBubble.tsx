import { useEffect } from 'react';
import type { ChatMessage as ChatMessageType } from '@/types';
import { useTTS } from '@/hooks/useTTS';
import { TTSButton } from '../shared/TTSButton';
import styles from './ChatBubble.module.css';

interface ChatBubbleProps {
  message: ChatMessageType;
  isLatest: boolean;
}

export function ChatBubble({ message, isLatest }: ChatBubbleProps) {
  const { speak, ttsEnabled } = useTTS();

  useEffect(() => {
    if (isLatest && message.role === 'coach' && ttsEnabled) {
      const timer = setTimeout(() => speak(message.text), 300);
      return () => clearTimeout(timer);
    }
  }, [isLatest, message.role, message.text, speak, ttsEnabled]);

  const isCoach = message.role === 'coach';
  const isUser = message.role === 'user';

  return (
    <div className={`${styles.row} ${isCoach ? styles.coachRow : isUser ? styles.userRow : styles.systemRow} animate-slide-up`}>
      {isCoach && (
        <div className={styles.avatar}>
          <span>👩‍🏫</span>
        </div>
      )}
      <div className={`${styles.bubble} ${isCoach ? styles.coachBubble : isUser ? styles.userBubble : styles.systemBubble}`}>
        <p className={styles.text}>{message.text}</p>
        {isCoach && (
          <div className={styles.actions}>
            <TTSButton onClick={() => speak(message.text)} />
          </div>
        )}
        {isUser && message.evaluation && (
          <div className={`${styles.evalBadge} ${message.evaluation.pass ? styles.passBadge : styles.failBadge}`}>
            {message.evaluation.pass ? '✓' : '✗'}
          </div>
        )}
      </div>
    </div>
  );
}
