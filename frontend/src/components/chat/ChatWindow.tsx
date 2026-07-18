import type { ChatMessage as ChatMessageType } from '@/types';
import { ChatBubble } from './ChatBubble';
import { TypingIndicator } from './TypingIndicator';
import { useAutoScroll } from '@/hooks/useAutoScroll';
import styles from './ChatWindow.module.css';

interface ChatWindowProps {
  messages: ChatMessageType[];
  isProcessing: boolean;
  onShadowRead?: (text: string) => void;
}

export function ChatWindow({ messages, isProcessing, onShadowRead }: ChatWindowProps) {
  // Track total text length (not just message count) so the view keeps
  // scrolling to the bottom while a coach reply is streaming in via deltas.
  const totalTextLength = messages.reduce((sum, m) => sum + m.text.length, 0);
  const isStreaming = messages.some((m) => m.isStreaming);
  const scrollRef = useAutoScroll([messages.length, totalTextLength, isProcessing]);

  return (
    <div className={styles.window} ref={scrollRef}>
      <div className={styles.inner}>
        {messages.map((msg, idx) => (
          <ChatBubble
            key={msg.id}
            message={msg}
            isLatest={idx === messages.length - 1 && msg.role === 'coach'}
            onShadowRead={onShadowRead}
          />
        ))}
        {isProcessing && !isStreaming && <TypingIndicator />}
      </div>
    </div>
  );
}
