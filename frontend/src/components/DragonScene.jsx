import { Suspense } from 'react';
import { Canvas } from '@react-three/fiber';
import { Bloom, EffectComposer } from '@react-three/postprocessing';
import { ACESFilmicToneMapping } from 'three';
import { Dragon } from './Dragon.jsx';
import { FireBreath } from './FireBreath.jsx';
import { Sparks } from './Sparks.jsx';

/**
 * Transparent full-screen 3D scene layered directly over the grayscale webcam feed.
 */
export function DragonScene({
  trackingRef,
  fxRef,
  modelExists,
  onModelReady,
  onModelError,
}) {
  return (
    <div className="scene-layer">
      <Canvas
        shadows
        dpr={[1, 2]}
        camera={{ position: [0, 0.35, 5.2], fov: 40, near: 0.1, far: 100 }}
        gl={{
          alpha: true,
          antialias: true,
          powerPreference: 'high-performance',
          toneMapping: ACESFilmicToneMapping,
          toneMappingExposure: 1.05,
        }}
      >
        {/* Lighting tuned so dark black dragon scales read cleanly against grayscale video */}
        <ambientLight intensity={0.42} color="#dce2ea" />
        <hemisphereLight args={['#f5f5f5', '#2a2a2a', 0.85]} />
        <directionalLight
          position={[4, 6, 5]}
          intensity={1.75}
          color="#f8f8f8"
          castShadow
        />
        <directionalLight
          position={[-4, 3, -3]}
          intensity={0.95}
          color="#b8c4d4"
        />

        <Suspense fallback={null}>
          <Dragon
            trackingRef={trackingRef}
            fxRef={fxRef}
            modelExists={modelExists}
            onModelReady={onModelReady}
            onModelError={onModelError}
          />
          {modelExists ? (
            <>
              <FireBreath fxRef={fxRef} />
              <Sparks fxRef={fxRef} />
            </>
          ) : null}
        </Suspense>

        <EffectComposer multisampling={0}>
          <Bloom
            mipmapBlur
            luminanceThreshold={0.78}
            intensity={0.72}
          />
        </EffectComposer>
      </Canvas>
    </div>
  );
}
