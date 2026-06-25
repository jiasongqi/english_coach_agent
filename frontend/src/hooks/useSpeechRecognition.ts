import { useState, useRef, useCallback, useEffect } from 'react';

export type RecognitionStatus = 'idle' | 'listening' | 'error';

interface UseSpeechRecognitionReturn {
  /** Final recognized text (committed after recognition ends) */
  transcript: string;
  /** Live interim text while still speaking */
  interim: string;
  /** Current recognition status */
  status: RecognitionStatus;
  /** Whether the browser supports speech recognition */
  isSupported: boolean;
  /** Start listening */
  start: () => void;
  /** Stop listening */
  stop: () => void;
  /** Reset transcript to empty */
  resetTranscript: () => void;
}

// Web Speech API type declarations
interface SpeechRecognitionEvent extends Event {
  readonly resultIndex: number;
  readonly results: SpeechRecognitionResultList;
}

interface SpeechRecognitionErrorEvent extends Event {
  readonly error: string;
  readonly message: string;
}

function getSpeechRecognition(): SpeechRecognitionConstructor | null {
  if (typeof window === 'undefined') return null;
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

export function useSpeechRecognition(
  lang = 'en-US',
): UseSpeechRecognitionReturn {
  const [transcript, setTranscript] = useState('');
  const [interim, setInterim] = useState('');
  const [status, setStatus] = useState<RecognitionStatus>('idle');
  const recognitionRef = useRef<SpeechRecognition | null>(null);
  const isSupported = typeof window !== 'undefined' && getSpeechRecognition() !== null;

  const start = useCallback(() => {
    const SRClass = getSpeechRecognition();
    if (!SRClass) return;

    // Stop any existing instance
    if (recognitionRef.current) {
      try { recognitionRef.current.abort(); } catch { /* ignore */ }
    }

    const recognition = new SRClass();
    recognition.lang = lang;
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
      setStatus('listening');
      setInterim('');
    };

    recognition.onresult = ((event: SpeechRecognitionEvent) => {
      let finalText = '';
      let interimText = '';

      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        if (result.isFinal) {
          finalText += result[0].transcript;
        } else {
          interimText += result[0].transcript;
        }
      }

      if (finalText) {
        setTranscript((prev) => (prev ? prev + ' ' + finalText : finalText));
      }
      setInterim(interimText);
    }) as EventListener;

    recognition.onerror = ((event: SpeechRecognitionErrorEvent) => {
      // 'aborted' and 'no-speech' are user-initiated or benign
      if (event.error === 'aborted' || event.error === 'no-speech') {
        setStatus('idle');
        return;
      }
      console.warn('[SpeechRecognition] error:', event.error);
      setStatus('error');
    }) as EventListener;

    recognition.onend = () => {
      setStatus((prev) => {
        // Only transition to idle if we're still in listening state
        // (avoid overriding 'error' status)
        return prev === 'listening' ? 'idle' : prev;
      });
      setInterim('');
    };

    recognitionRef.current = recognition;

    try {
      recognition.start();
    } catch (err) {
      console.warn('[SpeechRecognition] failed to start:', err);
      setStatus('error');
    }
  }, [lang]);

  const stop = useCallback(() => {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
    }
  }, []);

  const resetTranscript = useCallback(() => {
    setTranscript('');
    setInterim('');
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try { recognitionRef.current.abort(); } catch { /* ignore */ }
      }
    };
  }, []);

  return {
    transcript,
    interim,
    status,
    isSupported,
    start,
    stop,
    resetTranscript,
  };
}
