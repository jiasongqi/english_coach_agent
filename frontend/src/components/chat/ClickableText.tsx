import { useState, useMemo } from 'react';
import { WordPopover } from '@/components/shared/WordPopover';
import styles from './ClickableText.module.css';

const WORD_PATTERN = /^[a-zA-Z]+(?:'[a-zA-Z]+)?$/;

interface ClickableTextProps {
  text: string;
  /** Coach bubbles use gold highlights; user bubbles use lighter style */
  variant?: 'coach' | 'user';
}

export function ClickableText({ text, variant = 'coach' }: ClickableTextProps) {
  const [activeWord, setActiveWord] = useState<string | null>(null);
  const tokens = useMemo(() => text.split(/(\s+)/), [text]);

  return (
    <>
      {tokens.map((token, i) => {
        const bare = token.replace(/^[^a-zA-Z]+|[^a-zA-Z]+$/g, '');
        const isWord = bare.length > 1 && WORD_PATTERN.test(bare);

        if (!isWord) {
          return <span key={i}>{token}</span>;
        }

        return (
          <button
            key={i}
            type="button"
            className={`${styles.word} ${variant === 'user' ? styles.wordUser : ''}`}
            onClick={() => setActiveWord(bare)}
            title={`Look up "${bare}"`}
          >
            {token}
          </button>
        );
      })}

      {activeWord && (
        <WordPopover word={activeWord} onClose={() => setActiveWord(null)} />
      )}
    </>
  );
}
