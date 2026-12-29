import { forwardRef } from 'react';

/**
 * Full-screen mirrored webcam background rendered in original color.
 */
export const CameraView = forwardRef(function CameraView(_, ref) {
  return (
    <div className="camera-layer" aria-hidden="true">
      <video
        ref={ref}
        className="camera-video"
        autoPlay
        muted
        playsInline
      />
    </div>
  );
});
