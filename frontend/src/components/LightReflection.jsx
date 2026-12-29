import { useEffect, useRef } from 'react';
import gsap from 'gsap';

/**
 * Reflects dynamic fire light onto the grayscale webcam image using screen blending.
 * Driven from fxRef inside requestAnimationFrame with zero React re-renders.
 */
export function LightReflection({ fxRef }) {
  const layerRef = useRef(null);

  useEffect(() => {
    const el = layerRef.current;
    if (!el) return undefined;

    const state = { opacity: 0, x: 50, y: 50, radius: 34 };
    const setterOpacity = gsap.quickSetter(el, 'opacity');
    let rafId = 0;

    function tick() {
      const fx = fxRef.current;
      const intensity = fx ? fx.fireIntensity : 0;
      const targetX = fx ? fx.mouthScreenX * 100 : 50;
      const targetY = fx ? fx.mouthScreenY * 100 : 50;

      state.opacity += (intensity - state.opacity) * 0.16;
      state.x += (targetX - state.x) * 0.18;
      state.y += (targetY - state.y) * 0.18;
      state.radius = 28 + state.opacity * 46;

      const alphaCore = (0.04 + state.opacity * 0.50).toFixed(3);
      const alphaMid = (0.02 + state.opacity * 0.24).toFixed(3);

      setterOpacity(Math.min(1, state.opacity * 0.92 + 0.04));
      el.style.background =
        `radial-gradient(circle at ${state.x.toFixed(1)}% ${state.y.toFixed(1)}%, ` +
        `rgba(255, 196, 128, ${alphaCore}) 0%, ` +
        `rgba(255, 108, 28, ${alphaMid}) ${(state.radius * 0.45).toFixed(1)}%, ` +
        `rgba(180, 42, 8, 0) ${state.radius.toFixed(1)}%)`;

      rafId = window.requestAnimationFrame(tick);
    }

    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [fxRef]);

  return <div ref={layerRef} className="light-reflection-layer" aria-hidden="true" />;
}
