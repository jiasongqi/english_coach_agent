import { useState, useRef, useCallback } from 'react';
import styles from './TextInput.module.css';

interface TextInputProps {
  onSend: (text: string) => void;
  disabled: boolean;
  placeholder?: string;
  maxWords?: number;
}

export function TextInput({ onSend, disabled, placeholder = 'Type your answer in English...', maxWords }: TextInputProps) {
  const [text, setText] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const wordCount = text.trim() ? text.trim().split(/\s+/).length : 0;
  const isOverLimit = maxWords ? wordCount > maxWords : false;

  const handleSend = useCallback(() => {
    const trimmed = text.trim();
    if (!trimmed || disabled || isOverLimit) return;
    onSend(trimmed);
    setText('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  }, [text, disabled, isOverLimit, onSend]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setText(e.target.value);
    const el = e.target;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 120) + 'px';
  };

  return (
    <div className={styles.inputArea}>
      <div className={styles.inputRow}>
        <textarea
          ref={textareaRef}
          className={styles.textarea}
          value={text}
          onChange={handleInput}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          rows={1}
        />
        <button
          className={styles.sendBtn}
          onClick={handleSend}
          disabled={disabled || !text.trim() || isOverLimit}
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M22 2L11 13" />
            <path d="M22 2L15 22L11 13L2 9L22 2Z" />
          </svg>
        </button>
      </div>
      {maxWords && (
        <div className={`${styles.wordCount} ${isOverLimit ? styles.overLimit : ''}`}>
          {wordCount}/{maxWords} words
        </div>
      )}
    </div>
  );
}
