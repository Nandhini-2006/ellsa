import { useEffect, useRef } from 'react';

/**
 * Subtle corner vignette that deepens and takes on a faint ember edge
 * as fire intensity increases toward a full fist.
 */
export function Vignette({ fxRef }) {
  const layerRef = useRef(null);

  useEffect(() => {
    const el = layerRef.current;
    if (!el) return undefined;

    let smoothed = 0;
    let rafId = 0;

    function tick() {
      const target = fxRef.current ? fxRef.current.fireIntensity : 0;
      smoothed += (target - smoothed) * 0.14;

      const innerStop = (56 - smoothed * 16).toFixed(1);
      const midAlpha = (0.20 + smoothed * 0.24).toFixed(3);
      const edgeAlpha = (0.56 + smoothed * 0.30).toFixed(3);
      const emberR = Math.round(smoothed * 48);
      const emberG = Math.round(smoothed * 12);

      el.style.background =
        `radial-gradient(ellipse at center, ` +
        `rgba(0, 0, 0, 0) ${innerStop}%, ` +
        `rgba(${emberR}, ${emberG}, 0, ${midAlpha}) 82%, ` +
        `rgba(0, 0, 0, ${edgeAlpha}) 100%)`;

      rafId = window.requestAnimationFrame(tick);
    }

    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [fxRef]);

  return <div ref={layerRef} className="vignette-layer" aria-hidden="true" />;
}
