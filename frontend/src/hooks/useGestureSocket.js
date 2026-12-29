import { useEffect, useRef, useState } from 'react';
import { canEmitFire } from '../utils/coordinates.js';

const CAPTURE_WIDTH = 320;
const CAPTURE_HEIGHT = 240;
const JPEG_QUALITY = 0.65;
const REPLY_TIMEOUT_MS = 2500;
const MAX_RECONNECT_MS = 5000;

function resolveWebSocketUrl() {
  const envUrl = import.meta.env.VITE_WS_URL;
  if (envUrl) return envUrl;
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/ws/track`;
}

/**
 * Streams compact webcam JPEG frames over WebSocket with strict request/reply
 * backpressure: the next frame is sent ONLY after receiving the backend reply.
 *
 * High-frequency tracking data is written to trackingRef (zero React re-renders
 * per frame) so Three.js runs smoothly at 60 FPS.
 */
export function useGestureSocket(videoRef, cameraReady) {
  const trackingRef = useRef({
    detected: false,
    position: { x: 0.5, y: 0.5, z: 0.0 },
    gesture: 'none',
    rawGesture: 'none',
    openness: 1.0,
    fireIntensity: 0.0,
    handedness: null,
    confidence: 0.0,
    processingMs: 0.0,
  });

  const [connected, setConnected] = useState(false);
  const [backendError, setBackendError] = useState(null);
  const [activeGesture, setActiveGesture] = useState('none');

  const lastGestureRef = useRef('none');
  const lastErrorRef = useRef(null);

  useEffect(() => {
    if (!cameraReady) return undefined;

    let cancelled = false;
    let socket = null;
    let reconnectTimer = null;
    let watchdogTimer = null;
    let reconnectDelay = 600;
    let inFlight = false;
    let encoding = false;

    const canvas = document.createElement('canvas');
    canvas.width = CAPTURE_WIDTH;
    canvas.height = CAPTURE_HEIGHT;
    const ctx = canvas.getContext('2d', { willReadFrequently: false });

    function clearWatchdog() {
      if (watchdogTimer !== null) {
        window.clearTimeout(watchdogTimer);
        watchdogTimer = null;
      }
    }

    function sendNextFrame() {
      if (cancelled || inFlight || encoding) return;
      if (!socket || socket.readyState !== WebSocket.OPEN) return;

      const video = videoRef.current;
      if (!video || video.readyState < 2 || !video.videoWidth || !video.videoHeight) {
        window.setTimeout(sendNextFrame, 50);
        return;
      }

      encoding = true;
      ctx.drawImage(video, 0, 0, CAPTURE_WIDTH, CAPTURE_HEIGHT);

      canvas.toBlob(
        (blob) => {
          encoding = false;
          if (cancelled || !blob || !socket || socket.readyState !== WebSocket.OPEN) return;
          if (inFlight) return;
          inFlight = true;
          clearWatchdog();
          watchdogTimer = window.setTimeout(() => {
            inFlight = false;
            sendNextFrame();
          }, REPLY_TIMEOUT_MS);
          socket.send(blob);
        },
        'image/jpeg',
        JPEG_QUALITY
      );
    }

    function connect() {
      if (cancelled) return;
      const wsUrl = resolveWebSocketUrl();

      try {
        socket = new WebSocket(wsUrl);
      } catch (err) {
        setConnected(false);
        setBackendError(`Tracking socket failed to open: ${err?.message || 'Unknown error'}`);
        scheduleReconnect();
        return;
      }

      socket.onopen = () => {
        if (cancelled) {
          socket.close();
          return;
        }
        reconnectDelay = 600;
        inFlight = false;
        setConnected(true);
        if (lastErrorRef.current !== null) {
          lastErrorRef.current = null;
          setBackendError(null);
        }
        sendNextFrame();
      };

      socket.onmessage = (event) => {
        if (cancelled) return;
        clearWatchdog();
        inFlight = false;

        try {
          const data = JSON.parse(event.data);
          if (data.error) {
            if (lastErrorRef.current !== data.error) {
              lastErrorRef.current = data.error;
              setBackendError(data.error);
            }
          } else if (lastErrorRef.current !== null) {
            lastErrorRef.current = null;
            setBackendError(null);
          }

          const gesture = data.gesture || 'none';
          const fireAllowed = canEmitFire(gesture);
          const safeFire = fireAllowed ? Number(data.fire_intensity ?? 0) : 0;

          const state = trackingRef.current;
          state.detected = Boolean(data.detected);
          state.position.x = Number(data.position?.x ?? 0.5);
          state.position.y = Number(data.position?.y ?? 0.5);
          state.position.z = Number(data.position?.z ?? 0.0);
          state.gesture = gesture;
          state.rawGesture = data.raw_gesture || gesture;
          state.openness = Number(data.openness ?? 1.0);
          state.fireIntensity = Math.max(0, Math.min(1, safeFire));
          state.handedness = data.handedness || null;
          state.confidence = Number(data.confidence ?? 0);
          state.processingMs = Number(data.processing_ms ?? 0);

          if (gesture !== lastGestureRef.current) {
            lastGestureRef.current = gesture;
            setActiveGesture(gesture);
          }
        } catch {
          // Ignore malformed reply and keep loop alive
        }

        // Strict request/reply: send the next frame only after this reply is handled
        window.requestAnimationFrame(sendNextFrame);
      };

      socket.onerror = () => {
        if (!cancelled) {
          setConnected(false);
        }
      };

      socket.onclose = () => {
        clearWatchdog();
        inFlight = false;
        if (cancelled) return;
        setConnected(false);
        trackingRef.current.detected = false;
        trackingRef.current.gesture = 'none';
        trackingRef.current.fireIntensity = 0;
        if (lastGestureRef.current !== 'none') {
          lastGestureRef.current = 'none';
          setActiveGesture('none');
        }
        if (lastErrorRef.current !== 'Tracking backend disconnected. Retrying connection.') {
          lastErrorRef.current = 'Tracking backend disconnected. Retrying connection.';
          setBackendError('Tracking backend disconnected. Retrying connection.');
        }
        scheduleReconnect();
      };
    }

    function scheduleReconnect() {
      if (cancelled) return;
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      reconnectTimer = window.setTimeout(() => {
        reconnectDelay = Math.min(MAX_RECONNECT_MS, reconnectDelay * 1.5);
        connect();
      }, reconnectDelay);
    }

    connect();

    return () => {
      cancelled = true;
      clearWatchdog();
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      if (socket) {
        socket.onopen = null;
        socket.onmessage = null;
        socket.onerror = null;
        socket.onclose = null;
        socket.close();
      }
    };
  }, [videoRef, cameraReady]);

  return { trackingRef, connected, backendError, activeGesture };
}
