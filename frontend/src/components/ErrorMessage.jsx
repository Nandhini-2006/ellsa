/**
 * Minimal black-and-white notice displayed when camera, backend, or dragon.glb
 * needs attention. Never substitutes a different 3D model.
 */
export function ErrorMessage({ title, detail, code }) {
  if (!title && !detail) return null;

  return (
    <div className="error-notice" role="alert">
      {title ? <div className="error-notice-title">{title}</div> : null}
      {detail ? <div className="error-notice-detail">{detail}</div> : null}
      {code ? <code className="error-notice-code">{code}</code> : null}
    </div>
  );
}
