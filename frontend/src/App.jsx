import { useCallback, useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { CameraView } from './components/CameraView.jsx';
import { DragonScene } from './components/DragonScene.jsx';
import { LightReflection } from './components/LightReflection.jsx';
import { Vignette } from './components/Vignette.jsx';
import { InfoButton } from './components/InfoButton.jsx';
import { InstructionPanel } from './components/InstructionPanel.jsx';
import { ErrorMessage } from './components/ErrorMessage.jsx';
import { useCamera } from './hooks/useCamera.js';
import { useGestureSocket } from './hooks/useGestureSocket.js';

const DRAGON_GLB_URL = '/models/dragon.glb';

export default function App() {
  const { videoRef, ready: cameraReady, error: cameraError } = useCamera();
  const { trackingRef, connected, backendError, activeGesture } = useGestureSocket(
    videoRef,
    cameraReady
  );

  // Shared high-frequency effect state (zero React re-renders per frame)
  const fxRef = useRef({
    fireIntensity: 0,
    mouthWorldPos: new THREE.Vector3(0, 0.25, 0.8),
    mouthForward: new THREE.Vector3(0, 0, 1),
    mouthScreenX: 0.5,
    mouthScreenY: 0.5,
  });

  const [infoOpen, setInfoOpen] = useState(false);
  const [modelExists, setModelExists] = useState(false);
  const [modelReady, setModelReady] = useState(false);
  const [modelChecked, setModelChecked] = useState(false);
  const [modelError, setModelError] = useState(null);

  useEffect(() => {
    let active = true;
    async function checkModel() {
      try {
        const res = await fetch(DRAGON_GLB_URL, { method: 'HEAD', cache: 'no-store' });
        if (!active) return;
        const contentType = (res.headers.get('content-type') || '').toLowerCase();
        // Vite dev server returns index.html (text/html) for missing files in public/
        const validBinary = res.ok && !contentType.includes('text/html');
        setModelExists(validBinary);
        if (!validBinary) {
          setModelError('missing');
        }
      } catch {
        if (!active) return;
        setModelExists(false);
        setModelError('missing');
      } finally {
        if (active) setModelChecked(true);
      }
    }
    checkModel();
    return () => {
      active = false;
    };
  }, []);

  const handleToggleInfo = useCallback(() => {
    setInfoOpen((prev) => !prev);
  }, []);

  const handleCloseInfo = useCallback(() => {
    setInfoOpen(false);
  }, []);

  const handleModelReady = useCallback((ok) => {
    setModelReady(Boolean(ok));
    if (ok) setModelError(null);
  }, []);

  const handleModelError = useCallback((message) => {
    setModelReady(false);
    setModelError(message || 'Failed to load dragon.glb');
  }, []);

  // Determine single clean notice to show if anything needs user attention
  let notice = null;
  if (cameraError) {
    notice = {
      title: 'Camera Unavailable',
      detail: cameraError,
    };
  } else if (modelChecked && !modelExists) {
    notice = {
      title: 'Dragon Model Not Yet Exported',
      detail:
        'Blender is required to export Dragon_Baked_Actions.blend to dragon.glb. No substitute model is loaded.',
      code: 'blender --background assets/blend/Dragon_Baked_Actions.blend --python backend/scripts/export_dragon.py -- --render-preview',
    };
  } else if (modelError && modelError !== 'missing') {
    notice = {
      title: 'Dragon Model Error',
      detail: modelError,
    };
  } else if (backendError) {
    notice = {
      title: 'Tracking Service',
      detail: backendError,
    };
  }

  return (
    <main className="app-root">
      <CameraView ref={videoRef} />
      <LightReflection fxRef={fxRef} />
      <Vignette fxRef={fxRef} />

      <DragonScene
        trackingRef={trackingRef}
        fxRef={fxRef}
        modelExists={modelExists}
        onModelReady={handleModelReady}
        onModelError={handleModelError}
      />

      <InfoButton isOpen={infoOpen} onClick={handleToggleInfo} />
      <InstructionPanel
        isOpen={infoOpen}
        onClose={handleCloseInfo}
        connected={connected}
        activeGesture={activeGesture}
        modelReady={modelReady}
      />

      {notice ? (
        <ErrorMessage
          title={notice.title}
          detail={notice.detail}
          code={notice.code}
        />
      ) : null}
    </main>
  );
}
