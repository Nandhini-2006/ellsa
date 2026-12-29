import { Info } from 'lucide-react';

/**
 * The single interactive button on the screen (top-right corner).
 */
export function InfoButton({ isOpen, onClick }) {
  return (
    <button
      type="button"
      className="info-button"
      onClick={onClick}
      aria-label={isOpen ? 'Close gesture instructions' : 'Open gesture instructions'}
      aria-expanded={isOpen}
      aria-controls="gesture-instructions-panel"
    >
      <Info size={20} strokeWidth={1.6} aria-hidden="true" />
    </button>
  );
}
