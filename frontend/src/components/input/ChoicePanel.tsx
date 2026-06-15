import type { ChoiceOption } from '@/types';
import styles from './ChoicePanel.module.css';

interface ChoicePanelProps {
  choices: ChoiceOption[];
  onSelect: (choice: ChoiceOption) => void;
  disabled: boolean;
}

export function ChoicePanel({ choices, onSelect, disabled }: ChoicePanelProps) {
  return (
    <div className={styles.panel}>
      {choices.map((choice) => (
        <button
          key={choice.label}
          className={styles.choiceBtn}
          onClick={() => onSelect(choice)}
          disabled={disabled}
        >
          <span className={styles.label}>{choice.label}</span>
          <span className={styles.text}>{choice.text}</span>
        </button>
      ))}
    </div>
  );
}
