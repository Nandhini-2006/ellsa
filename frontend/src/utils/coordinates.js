/**
 * Coordinate conversion helpers between normalized mirrored hand coordinates
 * ([0, 1] x [0, 1]) and the Three.js world / screen space.
 */

export function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}

/**
 * Convert normalized screen-space hand coordinates (0..1, top-left origin)
 * into a comfortable dragon target position in world space.
 */
export function handToWorld(position, aspect = 16 / 9) {
  const nx = clamp(position?.x ?? 0.5, 0, 1);
  const ny = clamp(position?.y ?? 0.5, 0, 1);
  const nz = position?.z ?? 0;

  const spanX = clamp(aspect * 1.9, 2.2, 4.4);
  const spanY = 2.0;

  const worldX = (nx - 0.5) * spanX;
  const worldY = (0.5 - ny) * spanY - 0.45;
  const worldZ = clamp(-nz * 2.2, -1.1, 1.1);

  return { x: worldX, y: worldY, z: worldZ };
}

/**
 * Project a THREE.Vector3 in world space to normalized viewport coordinates [0, 1].
 */
export function projectToScreen01(worldVec, camera, target = { x: 0.5, y: 0.5 }) {
  const projected = worldVec.clone().project(camera);
  target.x = clamp((projected.x + 1) * 0.5, 0, 1);
  target.y = clamp((1 - projected.y) * 0.5, 0, 1);
  return target;
}

/**
 * Map tracking gesture label to the exact action clip name in Dragon_Baked_Actions.blend.
 * Keep the original spelling "Idel_New".
 */
export function gestureToActionName(gesture) {
  switch (gesture) {
    case 'victory':
      return 'Walk_New';
    case 'index':
      return 'Run_New';
    case 'thumbs_up':
      return 'Fly_New';
    case 'open_hand':
    case 'closing':
    case 'fist':
    case 'none':
    default:
      return 'Idel_New';
  }
}

/**
 * Returns true if the gesture is strictly allowed to emit closing-hand fire.
 * Victory, index, thumbs_up, and none NEVER count as closing the hand.
 */
export function canEmitFire(gesture) {
  return gesture === 'open_hand' || gesture === 'closing' || gesture === 'fist';
}
