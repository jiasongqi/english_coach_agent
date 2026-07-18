import type { ChoiceOption, InputMode } from '@/types';
import { ChoicePanel } from './ChoicePanel';
import { ChoiceLoading } from './ChoiceLoading';
import { TextInput } from './TextInput';

interface InputAreaProps {
  mode: InputMode;
  choices: ChoiceOption[] | null;
  onChoice: (choice: ChoiceOption) => void;
  onText: (text: string) => void;
  disabled: boolean;
  maxWords?: number;
  shadowListenKey?: number;
}

export function InputArea({
  mode,
  choices,
  onChoice,
  onText,
  disabled,
  maxWords,
  shadowListenKey,
}: InputAreaProps) {
  if (mode === 'choice') {
    if (choices && choices.length > 0) {
      return <ChoicePanel choices={choices} onSelect={onChoice} disabled={disabled} />;
    }
    // Only show the spinner while a turn is in flight. After scene_completed
    // the parent hides InputArea entirely; if we are idle with no choices,
    // render nothing instead of an endless "preparing options" spinner.
    return disabled ? <ChoiceLoading /> : null;
  }
  return (
    <TextInput
      onSend={onText}
      disabled={disabled}
      maxWords={maxWords}
      shadowListenKey={shadowListenKey}
    />
  );
}
