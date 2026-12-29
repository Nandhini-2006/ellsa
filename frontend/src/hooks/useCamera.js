import { useEffect, useRef, useState } from 'react';

/**
 * Request and manage the user's webcam stream for full-screen display
 * and lightweight frame capture.
 */
export function useCamera() {
  const videoRef = useRef(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    let stream = null;

    async function startCamera() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        if (active) {
          setError('Camera API is not available in this browser context.');
        }
        return;
      }

      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: 'user',
            width: { ideal: 1280 },
            height: { ideal: 720 },
            frameRate: { ideal: 60, min: 24 },
          },
          audio: false,
        });

        if (!active) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        const video = videoRef.current;
        if (video) {
          video.srcObject = stream;
          await video.play();
        }
        setReady(true);
        setError(null);
      } catch (err) {
        if (!active) return;
        const message =
          err?.name === 'NotAllowedError'
            ? 'Camera permission was denied. Allow webcam access to control the dragon.'
            : err?.name === 'NotFoundError'
              ? 'No camera device was found on this system.'
              : `Unable to start camera: ${err?.message || 'Unknown error'}`;
        setError(message);
        setReady(false);
      }
    }

    startCamera();

    return () => {
      active = false;
      if (stream) {
        stream.getTracks().forEach((track) => track.stop());
      }
      if (videoRef.current) {
        videoRef.current.srcObject = null;
      }
    };
  }, []);

  return { videoRef, ready, error };
}
