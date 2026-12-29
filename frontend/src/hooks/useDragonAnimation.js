import { useEffect, useRef } from 'react';
import { useAnimations } from '@react-three/drei';
import { gestureToActionName } from '../utils/coordinates.js';

const CROSSFADE_DURATION = 0.35;

/**
 * Manages smooth crossfading between the baked dragon armature actions:
 *   Idel_New (exact spelling from Dragon_Baked_Actions.blend)
 *   Walk_New
 *   Run_New
 *   Fly_New
 */
export function useDragonAnimation(animations, rootRef) {
  const { actions, names } = useAnimations(animations, rootRef);
  const currentActionNameRef = useRef(null);

  function resolveClipName(desired) {
    if (!names || names.length === 0) return null;
    if (actions[desired]) return desired;
    // Case-insensitive fallback while preserving exact spelling priority
    const lower = desired.toLowerCase();
    const match = names.find((n) => n.toLowerCase() === lower);
    if (match) return match;
    // Partial prefix match (e.g. if Blender added an NLA suffix)
    const partial = names.find((n) => n.toLowerCase().includes(lower));
    return partial || names[0];
  }

  useEffect(() => {
    const initialName = resolveClipName('Idel_New');
    if (!initialName || !actions[initialName]) return;
    const action = actions[initialName];
    action.reset().setEffectiveWeight(1).fadeIn(0.2).play();
    currentActionNameRef.current = initialName;

    return () => {
      Object.values(actions).forEach((a) => {
        if (a) a.stop();
      });
    };
  }, [actions, names]);

  function setGestureAnimation(gesture) {
    const desired = gestureToActionName(gesture);
    const nextName = resolveClipName(desired);
    if (!nextName || !actions[nextName]) return;
    if (nextName === currentActionNameRef.current) return;

    const prevName = currentActionNameRef.current;
    const prevAction = prevName ? actions[prevName] : null;
    const nextAction = actions[nextName];

    nextAction.reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();
    if (prevAction && prevAction !== nextAction) {
      prevAction.crossFadeTo(nextAction, CROSSFADE_DURATION, false);
    } else {
      nextAction.fadeIn(CROSSFADE_DURATION);
    }

    currentActionNameRef.current = nextName;
  }

  return { setGestureAnimation, availableClips: names };
}
