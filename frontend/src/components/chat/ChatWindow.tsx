import type { ChatMessage as ChatMessageType } from '@/types';
import { ChatBubble } from './ChatBubble';
import { TypingIndicator } from './TypingIndicator';
import { useAutoScroll } from '@/hooks/useAutoScroll';
import styles from './ChatWindow.module.css';

interface ChatWindowProps {
  messages: ChatMessageType[];
  isProcessing: boolean;
}

export function ChatWindow({ messages, isProcessing }: ChatWindowProps) {
  const scrollRef = useAutoScroll([messages.length, isProcessing]);

  return (
    <div className={styles.window} ref={scrollRef}>
      <div className={styles.inner}>
        {messages.map((msg, idx) => (
          <ChatBubble
            key={msg.id}
            message={msg}
            isLatest={idx === messages.length - 1 && msg.role === 'coach'}
          />
        ))}
        {isProcessing && <TypingIndicator />}
      </div>
    </div>
  );
}
