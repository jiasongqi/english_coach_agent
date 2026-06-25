import { useCallback } from 'react';
import { useSpeechRecognition } from '@/hooks/useSpeechRecognition';
import styles from './SpeechInput.module.css';

interface SpeechInputProps {
  /** Called with the final transcript when the user sends */
  onSend: (text: string) => void;
  disabled?: boolean;
}

export function SpeechInput({ onSend, disabled }: SpeechInputProps) {
  const { transcript, interim, status, isSupported, start, stop, resetTranscript } =
    useSpeechRecognition('en-US');

  const isListening = status === 'listening';
  const hasText = transcript.trim().length > 0;

  const handleMicClick = useCallback(() => {
    if (disabled) return;
    if (isListening) {
      stop();
    } else {
      resetTranscript();
      start();
    }
  }, [disabled, isListening, stop, resetTranscript, start]);

  const handleSend = useCallback(() => {
    const trimmed = transcript.trim();
    if (!trimmed || disabled) return;
    stop();
    onSend(trimmed);
    resetTranscript();
  }, [transcript, disabled, stop, onSend, resetTranscript]);

  const handleClear = useCallback(() => {
    stop();
    resetTranscript();
  }, [stop, resetTranscript]);

  if (!isSupported) {
    return (
      <div className={styles.container}>
        <div className={styles.notSupported}>
          <span className={styles.notSupportedIcon}>⚠️</span>
          <p>当前浏览器不支持语音识别</p>
          <p className={styles.notSupportedHint}>请使用 Chrome 或 Safari 浏览器</p>
        </div>
      </div>
    );
  }

  return (
    <div className={styles.container}>
      {/* Live transcript preview area */}
      <div className={styles.transcriptArea}>
        {hasText && (
          <p className={styles.transcriptText}>{transcript}</p>
        )}
        {interim && (
          <p className={styles.interimText}>{interim}</p>
        )}
        {!hasText && !interim && !isListening && (
          <p className={styles.placeholder}>点击下方麦克风开始说话...</p>
        )}
        {isListening && !hasText && !interim && (
          <p className={styles.listeningHint}>正在聆听，请说英语...</p>
        )}
      </div>

      {/* Status indicator */}
      {isListening && (
        <div className={styles.statusBar}>
          <span className={styles.pulseDot} />
          <span className={styles.statusText}>聆听中...</span>
        </div>
      )}
      {status === 'error' && (
        <div className={styles.statusBar}>
          <span className={styles.errorDot} />
          <span className={styles.statusText}>识别出错，请重试</span>
        </div>
      )}

      {/* Controls row */}
      <div className={styles.controls}>
        {hasText && (
          <button className={styles.clearBtn} onClick={handleClear} disabled={disabled}>
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 6L6 18" />
              <path d="M6 6L18 18" />
            </svg>
          </button>
        )}

        <button
          className={`${styles.micBtn} ${isListening ? styles.micActive : ''}`}
          onClick={handleMicClick}
          disabled={disabled}
        >
          {isListening ? (
            // Stop icon
            <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
              <rect x="6" y="6" width="12" height="12" rx="2" />
            </svg>
          ) : (
            // Microphone icon
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
              <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
              <line x1="12" y1="19" x2="12" y2="23" />
              <line x1="8" y1="23" x2="16" y2="23" />
            </svg>
          )}
        </button>

        <button
          className={styles.sendBtn}
          onClick={handleSend}
          disabled={disabled || !hasText}
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M22 2L11 13" />
            <path d="M22 2L15 22L11 13L2 9L22 2Z" />
          </svg>
        </button>
      </div>
    </div>
  );
}
