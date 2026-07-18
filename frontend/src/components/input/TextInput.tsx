import { useState, useRef, useCallback, useEffect } from 'react';
import { useSpeechRecognition } from '@/hooks/useSpeechRecognition';
import styles from './TextInput.module.css';

interface TextInputProps {
  onSend: (text: string) => void;
  disabled: boolean;
  placeholder?: string;
  maxWords?: number;
  /** Increment to auto-start mic after coach TTS (shadowing). */
  shadowListenKey?: number;
}

export function TextInput({
  onSend,
  disabled,
  placeholder = 'Type your answer in English...',
  maxWords,
  shadowListenKey = 0,
}: TextInputProps) {
  const [text, setText] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const { transcript, interim, status, isSupported, start, stop, resetTranscript } =
    useSpeechRecognition('en-US');
  const isListening = status === 'listening';

  const wordCount = text.trim() ? text.trim().split(/\s+/).length : 0;
  const isOverLimit = maxWords ? wordCount > maxWords : false;

  useEffect(() => {
    if (!isListening && !transcript && !interim) return;
    const spoken = [transcript, interim].filter(Boolean).join(' ').trim();
    if (spoken) setText(spoken);
  }, [transcript, interim, isListening]);

  useEffect(() => {
    if (!shadowListenKey || disabled || !isSupported) return;
    resetTranscript();
    setText('');
    const timer = setTimeout(() => start(), 300);
    return () => clearTimeout(timer);
  }, [shadowListenKey, disabled, isSupported, resetTranscript, start]);

  const handleMicClick = useCallback(() => {
    if (disabled || !isSupported) return;
    if (isListening) {
      stop();
      return;
    }
    resetTranscript();
    start();
  }, [disabled, isSupported, isListening, stop, resetTranscript, start]);

  const handleSend = useCallback(() => {
    if (isListening) stop();
    const trimmed = text.trim();
    if (!trimmed || disabled || isOverLimit) return;
    onSend(trimmed);
    setText('');
    resetTranscript();
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  }, [text, disabled, isOverLimit, onSend, isListening, stop, resetTranscript]);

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
          placeholder={isListening ? '正在聆听，请说英语...' : placeholder}
          disabled={disabled}
          rows={1}
        />
        {isSupported && (
          <button
            type="button"
            className={`${styles.micBtn} ${isListening ? styles.active : ''}`}
            onClick={handleMicClick}
            disabled={disabled}
            title={isListening ? '停止录音' : '语音输入'}
            aria-label={isListening ? '停止录音' : '语音输入'}
          >
            {isListening ? '⏹' : '🎤'}
          </button>
        )}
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
