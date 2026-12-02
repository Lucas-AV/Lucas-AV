// Copy of Lucas-AV.github.io/src/galaxy/shaders.js; Math.random -> seeded rand.
import { rand } from './seed.js'
// The black hole's shaders and the particle helpers, shared by the Galaxy and the reading view's backdrop.
import * as THREE from 'three'

/* event horizon: a camera-facing shader quad drawn around the dark sphere.
   Units: r = 1 is the shadow's edge. Photon ring hugs the shadow; the far side of the disk is bent over and under
   the shadow (lensed band, strongest at top and bottom); Doppler beaming brightens the approaching side. */
export const HORIZON_VERT = `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`
export const HORIZON_FRAG = `
  uniform float uTime; varying vec2 vUv;
  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }
  void main() {
    vec2 p = (vUv - 0.5) * 2.0;
    float r = length(p) * 3.2;
    float a = atan(p.y, p.x);
    if (r < 0.985) discard;
    float beam = 0.45 + 0.55 * pow(0.5 + 0.5 * cos(a - 2.6), 1.6);
    float swirl = noise(vec2(a * 3.0 - uTime * 0.6, r * 6.0 - uTime * 0.9));
    float photon = exp(-pow((r - 1.03) / 0.028, 2.0)) + 0.35 * exp(-pow((r - 1.09) / 0.05, 2.0));
    float vert = pow(abs(sin(a)), 1.4);
    float band = exp(-pow((r - (1.22 + 0.06 * vert)) / (0.07 + 0.11 * vert), 2.0)) * (0.25 + 0.75 * vert);
    float halo = exp(-(r - 1.0) * 2.4) * 0.22;
    vec3 hot = vec3(1.0, 0.95, 0.86), warm = vec3(1.0, 0.62, 0.28), deep = vec3(0.86, 0.25, 0.18);
    vec3 col = hot * photon * 1.9 * beam
             + mix(warm, hot, 0.35) * band * (0.55 + 0.6 * swirl) * beam * 1.15
             + mix(deep, warm, swirl) * halo * beam;
    float edge = smoothstep(3.2, 2.2, r);
    gl_FragColor = vec4(col * edge, 1.0);
  }`

/* accretion band: the disk's continuous light under its particles, a flat annulus in the disk's plane. Hot inside, red
   at the rim, faint streaks turning with it. Depth-tested: the shadow hides its far half, its near half crosses in front. */
export const BAND_VERT = `varying vec2 vP; void main() { vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`
export const BAND_FRAG = `
  uniform float uIn; uniform float uOut; uniform float uTime; uniform float uFade; varying vec2 vP;
  void main() {
    float t = (length(vP) - uIn) / (uOut - uIn);
    float a = atan(vP.y, vP.x);
    vec3 hot = vec3(1.0, 0.93, 0.8), mid = vec3(1.0, 0.6, 0.27), cold = vec3(0.72, 0.2, 0.18);
    vec3 col = t < 0.35 ? mix(hot, mid, t / 0.35) : mix(mid, cold, (t - 0.35) / 0.65);
    float streak = 0.75 + 0.25 * sin(a * 9.0 + t * 26.0 - uTime * 1.4);
    float alpha = smoothstep(0.0, 0.06, t) * pow(1.0 - t, 1.5) * streak * 0.6;
    gl_FragColor = vec4(col * alpha * uFade, 1.0); // uFade: dimmed while the camera skims the disk (see the scene)
  }`

export const gauss = () => (rand() + rand() + rand() - 1.5) / 1.5

export function glowTexture() {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const g = c.getContext('2d')
  const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64)
  gr.addColorStop(0, 'rgba(255,255,255,1)')
  gr.addColorStop(0.18, 'rgba(255,255,255,0.65)')
  gr.addColorStop(0.45, 'rgba(255,255,255,0.14)')
  gr.addColorStop(1, 'rgba(255,255,255,0)')
  g.fillStyle = gr
  g.fillRect(0, 0, 128, 128)
  return new THREE.CanvasTexture(c)
}

// Caps a points material's on-screen size at `px` CSS pixels (times the pixel ratio). Up close (the intro inside the
// accretion disk, the dive) attenuated sprites grow to hundreds of pixels and the additive overdraw stalls the GPU;
// from the usual distances they are far below the cap, so nothing changes there.
export function capPointSize(material, px, pixelRatio) {
  material.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader.replace('#include <fog_vertex>', `#include <fog_vertex>
      gl_PointSize = min(gl_PointSize, ${(px * pixelRatio).toFixed(1)});`)
  }
  material.customProgramCacheKey = () => 'cap' + px
  return material
}
