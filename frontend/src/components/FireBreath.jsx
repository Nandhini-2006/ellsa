import { useEffect, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { useTexture } from '@react-three/drei';
import * as THREE from 'three';
import glowVert from '../shaders/glow.vert?raw';
import glowFrag from '../shaders/glow.frag?raw';

const SHEET_COUNT = 72;
const PLUME_COUNT = 44;

const SHEET_VERT = `
attribute float aLife;
attribute float aSize;
attribute float aFrame;
attribute float aAlpha;

varying float vLife;
varying float vFrame;
varying float vAlpha;

void main() {
  vLife = aLife;
  vFrame = aFrame;
  vAlpha = aAlpha;

  vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mvPosition;
  gl_PointSize = aSize * (340.0 / max(1.0, -mvPosition.z));
}
`;

const SHEET_FRAG = `
uniform sampler2D uMap;
uniform float uIntensity;

varying float vLife;
varying float vFrame;
varying float vAlpha;

void main() {
  float frame = floor(mod(vFrame, 25.0));
  float col = mod(frame, 5.0);
  float row = floor(frame / 5.0);

  // Inset slightly inside each 5x5 cell to prevent neighbor bleeding
  vec2 local = mix(vec2(0.05), vec2(0.95), gl_PointCoord);
  vec2 uv = vec2(
    (col + local.x) / 5.0,
    ((4.0 - row) + (1.0 - local.y)) / 5.0
  );

  vec4 tex = texture2D(uMap, uv);
  float radial = smoothstep(0.5, 0.14, length(gl_PointCoord - vec2(0.5)));
  float alpha = tex.a * vAlpha * radial * uIntensity;
  if (alpha < 0.01) discard;

  // Boost hot white-gold core near the mouth, shifting deeper orange-red as life advances
  vec3 tint = mix(vec3(1.55, 1.15, 0.55), vec3(1.20, 0.35, 0.06), smoothstep(0.15, 0.95, vLife));
  gl_FragColor = vec4(tex.rgb * tint * (0.9 + 0.9 * uIntensity), alpha);
}
`;

const PLUME_VERT = `
attribute float aLife;
attribute float aSize;
attribute float aAlpha;
attribute float aAngle;

varying float vLife;
varying float vAlpha;
varying float vAngle;

void main() {
  vLife = aLife;
  vAlpha = aAlpha;
  vAngle = aAngle;

  vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mvPosition;
  gl_PointSize = aSize * (360.0 / max(1.0, -mvPosition.z));
}
`;

const PLUME_FRAG = `
uniform sampler2D uMap;
uniform float uIntensity;

varying float vLife;
varying float vAlpha;
varying float vAngle;

void main() {
  vec2 centered = gl_PointCoord - vec2(0.5);
  float c = cos(vAngle);
  float s = sin(vAngle);
  vec2 rotated = mat2(c, -s, s, c) * centered + vec2(0.5);

  vec4 tex = texture2D(uMap, clamp(rotated, 0.0, 1.0));
  float alpha = tex.a * vAlpha * 0.72 * uIntensity;
  if (alpha < 0.01) discard;

  vec3 color = mix(vec3(1.4, 0.95, 0.35), vec3(0.95, 0.22, 0.04), smoothstep(0.1, 0.9, vLife));
  gl_FragColor = vec4(tex.rgb * color * (0.75 + 0.85 * uIntensity), alpha);
}
`;

function createPool(count) {
  return {
    positions: new Float32Array(count * 3),
    velocities: new Float32Array(count * 3),
    ages: new Float32Array(count),
    lifetimes: new Float32Array(count),
    sizes: new Float32Array(count),
    alphas: new Float32Array(count),
    lifeNorm: new Float32Array(count),
    frames: new Float32Array(count),
    angles: new Float32Array(count),
  };
}

/**
 * Recreates the dragon's fire breath from its mouth bone using:
 *   - Ani_Fire_A.png (5x5 animated sprite sheet)
 *   - Fire_A_2.png (layered volumetric fire particles)
 *   - Custom GLSL glow core (glow.vert / glow.frag)
 *   - Dynamic warm mouth pointLight illuminating the dragon's scales
 */
export function FireBreath({ fxRef }) {
  const [fireSheetTex, firePlumeTex] = useTexture([
    '/textures/Ani_Fire_A.png',
    '/textures/Fire_A_2.png',
  ]);

  const glowMeshRef = useRef(null);
  const mouthLightRef = useRef(null);

  const sheetPool = useMemo(() => createPool(SHEET_COUNT), []);
  const plumePool = useMemo(() => createPool(PLUME_COUNT), []);

  const sheetGeo = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(sheetPool.positions, 3));
    geo.setAttribute('aLife', new THREE.BufferAttribute(sheetPool.lifeNorm, 1));
    geo.setAttribute('aSize', new THREE.BufferAttribute(sheetPool.sizes, 1));
    geo.setAttribute('aFrame', new THREE.BufferAttribute(sheetPool.frames, 1));
    geo.setAttribute('aAlpha', new THREE.BufferAttribute(sheetPool.alphas, 1));
    return geo;
  }, [sheetPool]);

  const plumeGeo = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(plumePool.positions, 3));
    geo.setAttribute('aLife', new THREE.BufferAttribute(plumePool.lifeNorm, 1));
    geo.setAttribute('aSize', new THREE.BufferAttribute(plumePool.sizes, 1));
    geo.setAttribute('aAlpha', new THREE.BufferAttribute(plumePool.alphas, 1));
    geo.setAttribute('aAngle', new THREE.BufferAttribute(plumePool.angles, 1));
    return geo;
  }, [plumePool]);

  const sheetMat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          uMap: { value: fireSheetTex },
          uIntensity: { value: 0 },
        },
        vertexShader: SHEET_VERT,
        fragmentShader: SHEET_FRAG,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      }),
    [fireSheetTex]
  );

  const plumeMat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          uMap: { value: firePlumeTex },
          uIntensity: { value: 0 },
        },
        vertexShader: PLUME_VERT,
        fragmentShader: PLUME_FRAG,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      }),
    [firePlumeTex]
  );

  const glowMat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          uTime: { value: 0 },
          uIntensity: { value: 0 },
          uInnerColor: { value: new THREE.Color(1.0, 0.94, 0.72) },
          uOuterColor: { value: new THREE.Color(1.0, 0.36, 0.05) },
        },
        vertexShader: glowVert,
        fragmentShader: glowFrag,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
      }),
    []
  );

  useEffect(() => {
    fireSheetTex.wrapS = THREE.ClampToEdgeWrapping;
    fireSheetTex.wrapT = THREE.ClampToEdgeWrapping;
    firePlumeTex.wrapS = THREE.ClampToEdgeWrapping;
    firePlumeTex.wrapT = THREE.ClampToEdgeWrapping;

    // Stagger initial ages so the cone fills smoothly as soon as fire ignites
    for (let i = 0; i < SHEET_COUNT; i += 1) {
      sheetPool.lifetimes[i] = 0.38 + Math.random() * 0.42;
      sheetPool.ages[i] = Math.random() * sheetPool.lifetimes[i];
      sheetPool.alphas[i] = 0;
    }
    for (let i = 0; i < PLUME_COUNT; i += 1) {
      plumePool.lifetimes[i] = 0.45 + Math.random() * 0.5;
      plumePool.ages[i] = Math.random() * plumePool.lifetimes[i];
      plumePool.alphas[i] = 0;
    }

    return () => {
      sheetGeo.dispose();
      plumeGeo.dispose();
      sheetMat.dispose();
      plumeMat.dispose();
      glowMat.dispose();
    };
  }, [fireSheetTex, firePlumeTex, sheetPool, plumePool, sheetGeo, plumeGeo, sheetMat, plumeMat, glowMat]);

  const tempRight = useMemo(() => new THREE.Vector3(), []);
  const tempUp = useMemo(() => new THREE.Vector3(), []);
  const worldUp = useMemo(() => new THREE.Vector3(0, 1, 0), []);
  const tempForward = useMemo(() => new THREE.Vector3(0, 0, 1), []);
  const tempOrigin = useMemo(() => new THREE.Vector3(0, 0, 0), []);

  useFrame((state, rawDelta) => {
    const dt = Math.min(rawDelta, 0.05);
    const fx = fxRef.current;
    if (!fx) return;

    const intensity = fx.fireIntensity;
    // Active jet starts above the soft idle ember glow threshold (0.08)
    const jetStrength = Math.max(0, Math.min(1, (intensity - 0.09) / 0.91));

    tempOrigin.copy(fx.mouthWorldPos);
    tempForward.copy(fx.mouthForward).normalize();
    tempRight.crossVectors(tempForward, worldUp);
    if (tempRight.lengthSq() < 1e-4) {
      tempRight.set(1, 0, 0);
    } else {
      tempRight.normalize();
    }
    tempUp.crossVectors(tempRight, tempForward).normalize();

    // Update volumetric mouth glow shader orb
    glowMat.uniforms.uTime.value = state.clock.elapsedTime;
    glowMat.uniforms.uIntensity.value = intensity;
    if (glowMeshRef.current) {
      glowMeshRef.current.position.copy(tempOrigin);
      const scale = 0.14 + intensity * 0.42 + Math.sin(state.clock.elapsedTime * 19) * 0.025 * intensity;
      glowMeshRef.current.scale.setScalar(scale);
      glowMeshRef.current.visible = intensity > 0.005;
    }

    // Update dynamic mouth pointLight illuminating the dragon
    if (mouthLightRef.current) {
      mouthLightRef.current.position.copy(tempOrigin).addScaledVector(tempForward, 0.28);
      const flicker = 0.9 + 0.18 * Math.sin(state.clock.elapsedTime * 27.0);
      mouthLightRef.current.intensity = (0.35 + intensity * 14.0) * flicker;
      mouthLightRef.current.distance = 3.5 + intensity * 5.5;
    }

    // Update 5x5 sprite sheet fire stream
    sheetMat.uniforms.uIntensity.value = jetStrength;
    for (let i = 0; i < SHEET_COUNT; i += 1) {
      const i3 = i * 3;
      sheetPool.ages[i] += dt;

      if (sheetPool.ages[i] >= sheetPool.lifetimes[i]) {
        sheetPool.ages[i] = 0;
        sheetPool.lifetimes[i] = 0.34 + Math.random() * 0.38;

        const spread = (0.14 + jetStrength * 0.38) * (Math.random() - 0.5);
        const rise = (0.14 + jetStrength * 0.32) * (Math.random() - 0.5) + 0.12;
        const speed = 1.6 + jetStrength * 4.6 + Math.random() * 1.4;

        sheetPool.positions[i3] = tempOrigin.x + (Math.random() - 0.5) * 0.08;
        sheetPool.positions[i3 + 1] = tempOrigin.y + (Math.random() - 0.5) * 0.08;
        sheetPool.positions[i3 + 2] = tempOrigin.z + (Math.random() - 0.5) * 0.08;

        sheetPool.velocities[i3] =
          tempForward.x * speed + tempRight.x * spread * speed + tempUp.x * rise * speed;
        sheetPool.velocities[i3 + 1] =
          tempForward.y * speed + tempRight.y * spread * speed + tempUp.y * rise * speed;
        sheetPool.velocities[i3 + 2] =
          tempForward.z * speed + tempRight.z * spread * speed + tempUp.z * rise * speed;
      }

      const life = Math.min(1, sheetPool.ages[i] / sheetPool.lifetimes[i]);
      sheetPool.lifeNorm[i] = life;

      // Apply forward movement and mild buoyancy curl
      sheetPool.positions[i3] += sheetPool.velocities[i3] * dt;
      sheetPool.positions[i3 + 1] += (sheetPool.velocities[i3 + 1] + 0.9 * life) * dt;
      sheetPool.positions[i3 + 2] += sheetPool.velocities[i3 + 2] * dt;

      sheetPool.sizes[i] = (0.35 + life * (0.95 + jetStrength * 1.45)) * (0.45 + 0.55 * jetStrength);
      sheetPool.frames[i] = life * 24.99;
      sheetPool.alphas[i] = Math.sin(life * Math.PI) * (0.85 - life * 0.25);
    }

    sheetGeo.attributes.position.needsUpdate = true;
    sheetGeo.attributes.aLife.needsUpdate = true;
    sheetGeo.attributes.aSize.needsUpdate = true;
    sheetGeo.attributes.aFrame.needsUpdate = true;
    sheetGeo.attributes.aAlpha.needsUpdate = true;

    // Update Fire_A_2 volumetric particle plume
    plumeMat.uniforms.uIntensity.value = jetStrength;
    for (let i = 0; i < PLUME_COUNT; i += 1) {
      const i3 = i * 3;
      plumePool.ages[i] += dt;

      if (plumePool.ages[i] >= plumePool.lifetimes[i]) {
        plumePool.ages[i] = 0;
        plumePool.lifetimes[i] = 0.42 + Math.random() * 0.45;
        plumePool.angles[i] = Math.random() * Math.PI * 2;

        const spread = (0.22 + jetStrength * 0.46) * (Math.random() - 0.5);
        const rise = (0.2 + jetStrength * 0.36) * (Math.random() - 0.5) + 0.16;
        const speed = 1.3 + jetStrength * 3.8 + Math.random() * 1.1;

        plumePool.positions[i3] = tempOrigin.x;
        plumePool.positions[i3 + 1] = tempOrigin.y;
        plumePool.positions[i3 + 2] = tempOrigin.z;

        plumePool.velocities[i3] =
          tempForward.x * speed + tempRight.x * spread * speed + tempUp.x * rise * speed;
        plumePool.velocities[i3 + 1] =
          tempForward.y * speed + tempRight.y * spread * speed + tempUp.y * rise * speed;
        plumePool.velocities[i3 + 2] =
          tempForward.z * speed + tempRight.z * spread * speed + tempUp.z * rise * speed;
      }

      const life = Math.min(1, plumePool.ages[i] / plumePool.lifetimes[i]);
      plumePool.lifeNorm[i] = life;
      plumePool.angles[i] += dt * (i % 2 === 0 ? 1.8 : -1.8);

      plumePool.positions[i3] += plumePool.velocities[i3] * dt;
      plumePool.positions[i3 + 1] += (plumePool.velocities[i3 + 1] + 1.15 * life) * dt;
      plumePool.positions[i3 + 2] += plumePool.velocities[i3 + 2] * dt;

      plumePool.sizes[i] = (0.45 + life * (1.25 + jetStrength * 1.65)) * (0.45 + 0.55 * jetStrength);
      plumePool.alphas[i] = Math.sin(life * Math.PI) * 0.72;
    }

    plumeGeo.attributes.position.needsUpdate = true;
    plumeGeo.attributes.aLife.needsUpdate = true;
    plumeGeo.attributes.aSize.needsUpdate = true;
    plumeGeo.attributes.aAlpha.needsUpdate = true;
    plumeGeo.attributes.aAngle.needsUpdate = true;
  });

  return (
    <group name="fire-breath">
      <pointLight
        ref={mouthLightRef}
        color="#ff8c38"
        intensity={0.4}
        decay={2}
        distance={5}
      />

      <mesh ref={glowMeshRef} material={glowMat} frustumCulled={false}>
        <sphereGeometry args={[1, 24, 24]} />
      </mesh>

      <points geometry={sheetGeo} material={sheetMat} frustumCulled={false} />
      <points geometry={plumeGeo} material={plumeMat} frustumCulled={false} />
    </group>
  );
}
