interface TTSButtonProps {
  onClick: () => void;
}

export function TTSButton({ onClick }: TTSButtonProps) {
  return (
    <button
      onClick={onClick}
      style={{
        background: 'none',
        border: 'none',
        cursor: 'pointer',
        padding: '2px',
        color: '#9CA3AF',
        fontSize: '14px',
        lineHeight: 1,
      }}
      title="Play audio"
    >
      🔊
    </button>
  );
}
