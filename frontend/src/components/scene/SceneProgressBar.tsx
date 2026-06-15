import styles from './SceneProgressBar.module.css';

interface SceneProgressBarProps {
  steps: { id: string; label: string }[];
  currentStepId: string;
  completedSteps: string[];
}

const STEP_LABELS: Record<string, string> = {
  order_food: 'Order Food',
  order_drink: 'Order Drink',
  confirm_price: 'Confirm Price',
  say_name: 'Say Name',
  say_job: 'Say Job',
  say_hobby: 'Say Hobby',
  find_apple: 'Find Apple',
  find_milk: 'Find Milk',
  check_price: 'Check Price',
};

export function SceneProgressBar({ steps, currentStepId, completedSteps }: SceneProgressBarProps) {
  return (
    <div className={styles.bar}>
      {steps.map((step, idx) => {
        const isCompleted = completedSteps.includes(step.id);
        const isCurrent = step.id === currentStepId;
        const label = STEP_LABELS[step.id] || step.label || step.id;

        return (
          <div key={step.id} className={styles.stepGroup}>
            {idx > 0 && (
              <div className={`${styles.line} ${isCompleted ? styles.lineCompleted : ''}`} />
            )}
            <div className={`${styles.circle} ${isCompleted ? styles.completed : isCurrent ? styles.current : styles.pending}`}>
              {isCompleted ? (
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                  <polyline points="20 6 9 17 4 12" />
                </svg>
              ) : (
                <span className={styles.stepNum}>{idx + 1}</span>
              )}
            </div>
            <span className={`${styles.label} ${isCurrent ? styles.labelCurrent : ''}`}>
              {label}
            </span>
          </div>
        );
      })}
    </div>
  );
}
