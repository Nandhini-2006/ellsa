varying vec3 vNormal;
varying vec3 vViewPosition;
varying vec2 vUv;

uniform float uTime;
uniform float uIntensity;

void main() {
  vUv = uv;

  // Subtle organic flicker displacement scaled by fire intensity
  float wobble = sin(position.x * 7.0 + uTime * 11.0)
               * cos(position.y * 6.0 - uTime * 9.0)
               * sin(position.z * 7.0 + uTime * 13.0);
  vec3 displaced = position + normal * wobble * (0.04 + 0.08 * uIntensity);

  vec4 mvPosition = modelViewMatrix * vec4(displaced, 1.0);
  vViewPosition = -mvPosition.xyz;
  vNormal = normalize(normalMatrix * normal);

  gl_Position = projectionMatrix * mvPosition;
}
