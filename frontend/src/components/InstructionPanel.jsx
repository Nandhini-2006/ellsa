import { useEffect, useRef } from 'react';
import gsap from 'gsap';

const GESTURE_ROWS = [
  ['Open hand', 'Calm idle with a soft ember glow at the mouth.'],
  ['Closing hand / Fist', 'Fire grows steadily, strongest at a full fist, with stronger glow and vignette.'],
  ['Victory (two fingers)', 'Walk forward smoothly. Does not ignite fire.'],
  ['Index finger only', 'Run forward smoothly. Does not ignite fire.'],
  ['Thumbs up', 'Take flight. Does not ignite fire.'],
  ['No hand visible', 'Returns to idle and fire fades away.'],
];

const GESTURE_LABELS = {
  none: 'No hand',
  open_hand: 'Open hand',
  closing: 'Closing hand',
  fist: 'Fist',
  victory: 'Victory',
  index: 'Index finger',
  thumbs_up: 'Thumbs up',
};

/**
 * Monochrome instruction overlay explaining all hand gestures and crediting 3DHaupt.com.
 */
export function InstructionPanel({ isOpen, onClose, connected, activeGesture, modelReady }) {
  const panelRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return undefined;
    if (panelRef.current) {
      gsap.fromTo(
        panelRef.current,
        { opacity: 0, y: -10 },
        { opacity: 1, y: 0, duration: 0.24, ease: 'power2.out' }
      );
    }

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        onClose();
      }
    }

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="instruction-backdrop"
      onClick={onClose}
      role="presentation"
    >
      <section
        id="gesture-instructions-panel"
        ref={panelRef}
        className="instruction-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="instruction-heading"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id="instruction-heading" className="instruction-title">
          Dragon Controls
        </h2>
        <p className="instruction-lead">
          Move your hand in front of the camera to guide the dragon smoothly across the frame.
        </p>

        <table className="gesture-table">
          <tbody>
            {GESTURE_ROWS.map(([name, description]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td>{description}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <footer className="instruction-footer">
          <div>
            Dragon model, rig, and textures by{' '}
            <span className="instruction-credit">3DHaupt.com</span>.
          </div>
          <div className="instruction-status">
            Tracking: {connected ? 'Connected' : 'Disconnected'} &mdash; Gesture:{' '}
            {GESTURE_LABELS[activeGesture] || 'None'} &mdash; Model:{' '}
            {modelReady ? 'Loaded' : 'Awaiting dragon.glb'}
          </div>
        </footer>
      </section>
    </div>
  );
}
