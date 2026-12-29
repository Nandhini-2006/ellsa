import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

const SPARK_COUNT = 120;

/**
 * Instanced elongated glowing sparks streaking outward from the dragon's mouth.
 */
export function Sparks({ fxRef }) {
  const meshRef = useRef(null);

  const data = useMemo(() => {
    return {
      positions: new Float32Array(SPARK_COUNT * 3),
      velocities: new Float32Array(SPARK_COUNT * 3),
      ages: new Float32Array(SPARK_COUNT),
      lifetimes: new Float32Array(SPARK_COUNT),
    };
  }, []);

  const geometry = useMemo(() => new THREE.BoxGeometry(0.022, 0.022, 0.14), []);
  const material = useMemo(
    () =>
      new THREE.MeshBasicMaterial({
        color: new THREE.Color('#ffcf7a'),
        transparent: true,
        opacity: 0.95,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        toneMapped: false,
      }),
    []
  );

  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tempDir = useMemo(() => new THREE.Vector3(), []);
  const tempRight = useMemo(() => new THREE.Vector3(), []);
  const tempUp = useMemo(() => new THREE.Vector3(), []);
  const worldUp = useMemo(() => new THREE.Vector3(0, 1, 0), []);
  const lookTarget = useMemo(() => new THREE.Vector3(), []);

  useEffect(() => {
    for (let i = 0; i < SPARK_COUNT; i += 1) {
      data.lifetimes[i] = 0.35 + Math.random() * 0.65;
      data.ages[i] = Math.random() * data.lifetimes[i];
    }
    return () => {
      geometry.dispose();
      material.dispose();
    };
  }, [data, geometry, material]);

  useFrame((state, rawDelta) => {
    const mesh = meshRef.current;
    const fx = fxRef.current;
    if (!mesh || !fx) return;

    const dt = Math.min(rawDelta, 0.05);
    const intensity = fx.fireIntensity;
    const active = Math.max(0, Math.min(1, (intensity - 0.12) / 0.88));

    tempDir.copy(fx.mouthForward).normalize();
    tempRight.crossVectors(tempDir, worldUp);
    if (tempRight.lengthSq() < 1e-4) {
      tempRight.set(1, 0, 0);
    } else {
      tempRight.normalize();
    }
    tempUp.crossVectors(tempRight, tempDir).normalize();

    const origin = fx.mouthWorldPos;
    const t = state.clock.elapsedTime;

    for (let i = 0; i < SPARK_COUNT; i += 1) {
      const i3 = i * 3;
      data.ages[i] += dt;

      if (data.ages[i] >= data.lifetimes[i]) {
        data.ages[i] = 0;
        data.lifetimes[i] = 0.35 + Math.random() * 0.62;

        const spreadR = (Math.random() - 0.5) * (0.9 + active * 2.4);
        const spreadU = (Math.random() - 0.35) * (0.9 + active * 2.2);
        const speed = 2.6 + active * 6.0 + Math.random() * 2.2;

        data.positions[i3] = origin.x + (Math.random() - 0.5) * 0.12;
        data.positions[i3 + 1] = origin.y + (Math.random() - 0.5) * 0.12;
        data.positions[i3 + 2] = origin.z + (Math.random() - 0.5) * 0.12;

        data.velocities[i3] = tempDir.x * speed + tempRight.x * spreadR + tempUp.x * spreadU;
        data.velocities[i3 + 1] = tempDir.y * speed + tempRight.y * spreadR + tempUp.y * spreadU;
        data.velocities[i3 + 2] = tempDir.z * speed + tempRight.z * spreadR + tempUp.z * spreadU;
      }

      // Gravity and gentle swirl turbulence
      data.velocities[i3 + 1] -= 1.8 * dt;
      data.velocities[i3] += Math.sin(t * 9.0 + i) * 0.9 * dt;
      data.velocities[i3 + 2] += Math.cos(t * 8.0 + i * 1.3) * 0.9 * dt;

      data.positions[i3] += data.velocities[i3] * dt;
      data.positions[i3 + 1] += data.velocities[i3 + 1] * dt;
      data.positions[i3 + 2] += data.velocities[i3 + 2] * dt;

      const life = Math.min(1, data.ages[i] / data.lifetimes[i]);
      const scale = active > 0.01 ? (1.0 - life) * (0.55 + active * 0.95) : 0.0;

      dummy.position.set(data.positions[i3], data.positions[i3 + 1], data.positions[i3 + 2]);
      lookTarget.set(
        data.positions[i3] + data.velocities[i3],
        data.positions[i3 + 1] + data.velocities[i3 + 1],
        data.positions[i3 + 2] + data.velocities[i3 + 2]
      );
      dummy.lookAt(lookTarget);
      dummy.scale.set(scale, scale, scale * (0.9 + active * 1.35));
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    }

    material.opacity = Math.min(1, active * 1.15);
    mesh.instanceMatrix.needsUpdate = true;
  });

  return (
    <instancedMesh
      ref={meshRef}
      args={[geometry, material, SPARK_COUNT]}
      frustumCulled={false}
      name="fire-sparks"
    />
  );
}
