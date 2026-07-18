import { useEffect, useState } from 'react';
import { lookupWord, type WordDefinition } from '@/services/dictionaryApi';
import { useTTS } from '@/hooks/useTTS';
import styles from './WordPopover.module.css';

interface WordPopoverProps {
  word: string;
  onClose: () => void;
}

export function WordPopover({ word, onClose }: WordPopoverProps) {
  const { speak } = useTTS();
  const [data, setData] = useState<WordDefinition | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(false);
    lookupWord(word).then((result) => {
      if (cancelled) return;
      setData(result);
      setError(!result);
      setLoading(false);
    });
    return () => { cancelled = true; };
  }, [word]);

  return (
    <div className={styles.overlay} onClick={onClose} role="presentation">
      <div className={styles.card} onClick={(e) => e.stopPropagation()} role="dialog" aria-label={`Definition of ${word}`}>
        <button type="button" className={styles.closeBtn} onClick={onClose} aria-label="Close">×</button>

        {loading && <p className={styles.loading}>查词中…</p>}

        {!loading && error && (
          <p className={styles.error}>暂未找到 “{word}” 的释义</p>
        )}

        {!loading && data && (
          <>
            <div className={styles.head}>
              <h3 className={styles.word}>{data.word}</h3>
              {data.phonetic && <span className={styles.phonetic}>{data.phonetic}</span>}
              <button
                type="button"
                className={styles.speakBtn}
                onClick={() => speak(data.word)}
                title="朗读单词"
              >
                🔊
              </button>
            </div>

            {data.partOfSpeech && (
              <span className={styles.pos}>{data.partOfSpeech}</span>
            )}

            {data.translation && (
              <p className={styles.translation}>{data.translation}</p>
            )}

            {data.definition && (
              <p className={styles.definition}>
                <span className={styles.label}>英文</span>
                {data.definition}
              </p>
            )}

            {data.examples.length > 0 && (
              <div className={styles.examples}>
                <p className={styles.examplesTitle}>常用场景</p>
                <ul className={styles.exampleList}>
                  {data.examples.map((ex) => (
                    <li key={ex.en} className={styles.exampleItem}>
                      <button
                        type="button"
                        className={styles.exampleSpeak}
                        onClick={() => speak(ex.en)}
                        title="朗读例句"
                        aria-label="朗读例句"
                      >
                        🔊
                      </button>
                      <div className={styles.exampleText}>
                        <p className={styles.exampleEn}>{ex.en}</p>
                        {ex.zh && <p className={styles.exampleZh}>{ex.zh}</p>}
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {data.synonyms.length > 0 && (
              <p className={styles.synonyms}>
                近义词：{data.synonyms.join(', ')}
              </p>
            )}
          </>
        )}
      </div>
    </div>
  );
}
