varying vec3 vNormal;
varying vec3 vViewPosition;
varying vec2 vUv;

uniform float uTime;
uniform float uIntensity;
uniform vec3 uInnerColor;
uniform vec3 uOuterColor;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
    mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

void main() {
  vec3 normal = normalize(vNormal);
  vec3 viewDir = normalize(vViewPosition);

  float ndv = clamp(dot(normal, viewDir), 0.0, 1.0);
  // Soft volumetric core that stays hot in the center and feathers cleanly at edges
  float core = pow(ndv, 1.55);
  float rim = pow(1.0 - ndv, 2.2);

  float n1 = noise(vUv * 5.0 + vec2(uTime * 2.4, -uTime * 3.1));
  float n2 = noise(vUv * 9.0 + vec2(-uTime * 3.6, uTime * 2.2));
  float flicker = 0.80 + 0.35 * (0.6 * n1 + 0.4 * n2);

  vec3 color = mix(uOuterColor, uInnerColor, smoothstep(0.15, 0.88, core));
  color += uOuterColor * rim * 0.45;

  float energy = clamp(uIntensity, 0.0, 1.0);
  float alpha = smoothstep(0.04, 0.95, core) * flicker * (0.12 + 0.88 * energy);

  if (energy <= 0.002) {
    discard;
  }

  gl_FragColor = vec4(color * (0.65 + 1.85 * energy) * flicker, clamp(alpha, 0.0, 1.0));
}
