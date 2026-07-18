import { useEffect } from 'react';
import type { ChatMessage as ChatMessageType } from '@/types';
import { useTTS } from '@/hooks/useTTS';
import { TTSButton } from '../shared/TTSButton';
import { ClickableText } from './ClickableText';
import { InlineTurnFeedback } from './InlineTurnFeedback';
import styles from './ChatBubble.module.css';

interface ChatBubbleProps {
  message: ChatMessageType;
  isLatest: boolean;
  onShadowRead?: (text: string) => void;
}

export function ChatBubble({ message, isLatest, onShadowRead }: ChatBubbleProps) {
  const { speak, ttsEnabled } = useTTS();

  useEffect(() => {
    // Wait until streaming is done (isStreaming undefined/false) so we
    // speak the full reply once, not on every incremental delta chunk.
    if (isLatest && message.role === 'coach' && ttsEnabled && !message.isStreaming) {
      const timer = setTimeout(() => speak(message.text), 300);
      return () => clearTimeout(timer);
    }
  }, [isLatest, message.role, message.text, message.isStreaming, speak, ttsEnabled]);

  const isCoach = message.role === 'coach';
  const isUser = message.role === 'user';

  return (
    <>
      <div className={`${styles.row} ${isCoach ? styles.coachRow : isUser ? styles.userRow : styles.systemRow} animate-slide-up`}>
        {isCoach && (
          <div className={styles.avatar}>
            <span>👩‍🏫</span>
          </div>
        )}
        <div className={`${styles.bubble} ${isCoach ? styles.coachBubble : isUser ? styles.userBubble : styles.systemBubble}`}>
          <p className={styles.text}>
            {isCoach || isUser ? (
              <ClickableText text={message.text} variant={isUser ? 'user' : 'coach'} />
            ) : (
              message.text
            )}
            {message.isStreaming && <span className={styles.streamingCursor} aria-hidden="true" />}
          </p>
          {isCoach && !message.isStreaming && (
            <div className={styles.actions}>
              <TTSButton onClick={() => speak(message.text)} />
              {onShadowRead && (
                <button
                  type="button"
                  className={styles.shadowBtn}
                  onClick={() => onShadowRead(message.text)}
                  title="跟读：先听再录"
                  aria-label="跟读"
                >
                  🎤
                </button>
              )}
            </div>
          )}
          {isUser && message.evaluation && (
            <div className={`${styles.evalBadge} ${message.evaluation.pass ? styles.passBadge : styles.failBadge}`}>
              {message.evaluation.pass ? '✓' : '✗'}
            </div>
          )}
        </div>
      </div>

      {isUser && message.evaluation && (
        <InlineTurnFeedback
          pass={message.evaluation.pass}
          improvementPoint={message.evaluation.improvementPoint}
          mistakes={message.evaluation.mistakes}
        />
      )}
    </>
  );
}
