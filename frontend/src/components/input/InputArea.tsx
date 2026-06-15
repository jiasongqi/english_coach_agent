import type { ChoiceOption, InputMode } from '@/types';
import { ChoicePanel } from './ChoicePanel';
import { TextInput } from './TextInput';

interface InputAreaProps {
  mode: InputMode;
  choices: ChoiceOption[] | null;
  onChoice: (choice: ChoiceOption) => void;
  onText: (text: string) => void;
  disabled: boolean;
  maxWords?: number;
}

export function InputArea({ mode, choices, onChoice, onText, disabled, maxWords }: InputAreaProps) {
  if (mode === 'choice' && choices) {
    return <ChoicePanel choices={choices} onSelect={onChoice} disabled={disabled} />;
  }
  return <TextInput onSend={onText} disabled={disabled} maxWords={maxWords} />;
}
