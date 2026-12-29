import { Component, useEffect, useMemo, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { useDragonAnimation } from '../hooks/useDragonAnimation.js';
import { handToWorld, lerp, projectToScreen01 } from '../utils/coordinates.js';

const MODEL_URL = '/models/dragon.glb';

function findDragonAnchorBones(root) {
  let head = null;
  let upperLip = null;
  let lowerLip = null;
  let tongue = null;

  root.traverse((obj) => {
    const name = (obj.name || '').toLowerCase();
    if (!head && name === 'head') head = obj;
    if (!upperLip && name === 'upper_lip') upperLip = obj;
    if (!lowerLip && name === 'lower_lip') lowerLip = obj;
    if (!tongue && (name === 'tongue_2' || name === 'tongue_1' || name === 'tongue')) tongue = obj;
  });

  return { head, upperLip, lowerLip, tongue };
}

class DragonErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: '' };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      message: error?.message || 'Failed to load dragon.glb',
    };
  }

  componentDidCatch(error) {
    if (this.props.onError) {
      this.props.onError(error?.message || 'Failed to load dragon.glb');
    }
  }

  render() {
    if (this.state.hasError) return null;
    return this.props.children;
  }
}

function DragonInner({ trackingRef, fxRef, onReady }) {
  const { scene, animations } = useGLTF(MODEL_URL);
  const groupRef = useRef(null);
  const modelWrapRef = useRef(null);
  const anchorsRef = useRef({ head: null, upperLip: null, lowerLip: null, tongue: null });
  const lastGestureRef = useRef('none');
  const { camera, size } = useThree();

  const { setGestureAnimation } = useDragonAnimation(animations, modelWrapRef);

  // Normalize dragon scale and orientation cleanly from its bounding box
  const { scale, offset } = useMemo(() => {
    const box = new THREE.Box3().setFromObject(scene);
    const dim = new THREE.Vector3();
    const center = new THREE.Vector3();
    box.getSize(dim);
    box.getCenter(center);

    const maxDim = Math.max(dim.x, dim.y, dim.z, 0.001);
    const targetSize = 3.8;
    const normScale = targetSize / maxDim;

    return {
      scale: normScale,
      offset: new THREE.Vector3(-center.x * normScale, -center.y * normScale, -center.z * normScale),
    };
  }, [scene]);

  useEffect(() => {
    scene.traverse((child) => {
      if (child.isMesh) {
        child.castShadow = true;
        child.receiveShadow = true;
        if (child.material) {
          child.material.side = THREE.DoubleSide;
          child.material.needsUpdate = true;
        }
      }
    });

    anchorsRef.current = findDragonAnchorBones(scene);
    if (onReady) onReady(true);
  }, [scene, onReady]);

  const headWorldPos = useMemo(() => new THREE.Vector3(), []);
  const upperLipPos = useMemo(() => new THREE.Vector3(), []);
  const lowerLipPos = useMemo(() => new THREE.Vector3(), []);
  const mouthMidPos = useMemo(() => new THREE.Vector3(), []);
  const forwardVec = useMemo(() => new THREE.Vector3(), []);
  const mouthOffset = useMemo(() => new THREE.Vector3(), []);
  const screenTmp = useMemo(() => ({ x: 0.5, y: 0.5 }), []);

  useFrame((state, rawDelta) => {
    const dt = Math.min(rawDelta, 0.05);
    const tracking = trackingRef.current;
    const fx = fxRef.current;
    const root = groupRef.current;
    if (!tracking || !fx || !root) return;

    // Crossfade animations when the stabilized gesture changes
    if (tracking.gesture !== lastGestureRef.current) {
      lastGestureRef.current = tracking.gesture;
      setGestureAnimation(tracking.gesture);
    }

    // Smoothly follow hand position in 3D space
    const aspect = size.width / Math.max(1, size.height);
    const target = tracking.detected
      ? handToWorld(tracking.position, aspect)
      : { x: 0, y: -0.25, z: 0 };

    const smoothRate = 1 - Math.exp(-5.0 * dt);
    root.position.x = lerp(root.position.x, target.x, smoothRate);
    root.position.y = lerp(root.position.y, target.y, smoothRate);
    root.position.z = lerp(root.position.z, target.z, smoothRate);

    // Subtle 3/4 showcase angle so wings, body, and fire breath read clearly in profile
    const baseYaw = -0.35;
    const targetYaw = tracking.detected
      ? baseYaw + (tracking.position.x - 0.5) * 0.78
      : baseYaw + Math.sin(state.clock.elapsedTime * 0.35) * 0.14;
    const targetPitch = tracking.detected ? (tracking.position.y - 0.5) * 0.22 : 0;
    root.rotation.y = lerp(root.rotation.y, targetYaw, smoothRate * 0.8);
    root.rotation.x = lerp(root.rotation.x, targetPitch, smoothRate * 0.8);

    // Smooth fire intensity inside fxRef (read by FireBreath, Sparks, LightReflection, Vignette)
    const fireRate = tracking.fireIntensity > fx.fireIntensity ? 1 - Math.exp(-9.0 * dt) : 1 - Math.exp(-6.0 * dt);
    fx.fireIntensity = lerp(fx.fireIntensity, tracking.fireIntensity, fireRate);

    // Compute exact mouth opening and forward vector from head -> upper_lip/lower_lip midpoint
    const { head, upperLip, lowerLip, tongue } = anchorsRef.current;
    if (upperLip && lowerLip && head) {
      head.getWorldPosition(headWorldPos);
      upperLip.getWorldPosition(upperLipPos);
      lowerLip.getWorldPosition(lowerLipPos);
      mouthMidPos.addVectors(upperLipPos, lowerLipPos).multiplyScalar(0.5);
      forwardVec.subVectors(mouthMidPos, headWorldPos);
      if (forwardVec.lengthSq() < 1e-5) {
        forwardVec.set(0, 0, 1).applyQuaternion(root.quaternion);
      }
      forwardVec.normalize();
      mouthOffset.copy(forwardVec).multiplyScalar(0.12);
      fx.mouthWorldPos.copy(mouthMidPos).add(mouthOffset);
      fx.mouthForward.copy(forwardVec);
    } else if (tongue && head) {
      head.getWorldPosition(headWorldPos);
      tongue.getWorldPosition(mouthMidPos);
      forwardVec.subVectors(mouthMidPos, headWorldPos);
      if (forwardVec.lengthSq() < 1e-5) {
        forwardVec.set(0, 0, 1).applyQuaternion(root.quaternion);
      }
      forwardVec.normalize();
      fx.mouthWorldPos.copy(mouthMidPos).addScaledVector(forwardVec, 0.14);
      fx.mouthForward.copy(forwardVec);
    } else if (head) {
      head.getWorldPosition(headWorldPos);
      forwardVec.set(0, 0, 1).applyQuaternion(root.quaternion).normalize();
      fx.mouthWorldPos.copy(headWorldPos).addScaledVector(forwardVec, 0.35);
      fx.mouthForward.copy(forwardVec);
    } else {
      fx.mouthWorldPos.set(root.position.x, root.position.y + 0.55, root.position.z + 0.9);
      fx.mouthForward.set(0, 0, 1).applyQuaternion(root.quaternion).normalize();
    }

    projectToScreen01(fx.mouthWorldPos, camera, screenTmp);
    fx.mouthScreenX = screenTmp.x;
    fx.mouthScreenY = screenTmp.y;
  });

  return (
    <group ref={groupRef} position={[0, -0.25, 0]} name="dragon-root">
      <group ref={modelWrapRef} scale={scale} position={[offset.x, offset.y, offset.z]}>
        <primitive object={scene} />
      </group>
    </group>
  );
}

/**
 * Checks whether /models/dragon.glb exists before invoking useGLTF so the app
 * cleanly reports a missing Blender export instead of substituting another model.
 */
export function Dragon({ trackingRef, fxRef, modelExists, onModelReady, onModelError }) {
  if (!modelExists) return null;

  return (
    <DragonErrorBoundary onError={onModelError}>
      <DragonInner trackingRef={trackingRef} fxRef={fxRef} onReady={onModelReady} />
    </DragonErrorBoundary>
  );
}
