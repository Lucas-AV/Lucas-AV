// Copy of Lucas-AV.github.io/src/galaxy/backdrop.js for the README hero: Math.random -> seeded rand, rendered at
// devicePixelRatio (sharp, not blurred).
import { rand } from './seed.js'
// The reading view's hero backdrop on desktops: the Galaxy's black hole (same shaders) with its disk, band of light and
// spiral arms, under bloom, seen a little above the disk. The page blurs it (CSS). Lazy chunk: reading loads it only
// on wide screens with WebGL and motion allowed.
import * as THREE from 'three'
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js'
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js'
import { HORIZON_VERT, HORIZON_FRAG, BAND_VERT, BAND_FRAG, gauss, glowTexture, capPointSize } from './shaders.js'

// offset(w, h): the view offset in px that places the hole on screen ([x, y]; negative moves it right / down).
// zoom(w, h): camera zoom (below 1 shows more; the 404 uses it on portrait screens, where the hole would overflow).
export function createBackdrop(canvas, { offset = () => [0, 0], zoom = () => 1 } = {}) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true }) // no blank frames on recomposite (see scene.js)
  // README hero: full device pixel ratio (the portfolio uses 1x because it blurs it).
  renderer.setPixelRatio(window.devicePixelRatio)
  const scene = new THREE.Scene()
  scene.background = new THREE.Color('#0e0d0b')
  const camera = new THREE.PerspectiveCamera(50, 1, 1, 8000)
  const GLOW = glowTexture()
  const points = (pos, col, size, opacity) => {
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3))
    // Capped: the dive ends inside the disk (see capPointSize).
    return new THREE.Points(g, capPointSize(new THREE.PointsMaterial({ size, map: GLOW, vertexColors: true, transparent: true, opacity, depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true }), 16, renderer.getPixelRatio()))
  }
  const glow = (color, size, opacity) => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: GLOW, color, transparent: true, opacity, depthWrite: false, blending: THREE.AdditiveBlending }))
    s.scale.set(size, size, 1)
    return s
  }
  // The Galaxy's arms, in fewer particles (the backdrop is blurred).
  const spiral = ({ count, thickness, a, b, size, opacity, span: [t0, t1], spread = 1 }) => {
    const pos = [], col = [], ca = new THREE.Color(a), cb = new THREE.Color(b), c = new THREE.Color()
    for (let i = 0; i < count; i++) {
      const u = Math.pow(rand(), 0.75), t = t0 + u * (t1 - t0), r = 18 + t * 1050
      const ang = (i % 3) / 3 * Math.PI * 2 + t * 5.2 + gauss() * 0.42 * spread * (1 - t * 0.4)
      pos.push(Math.cos(ang) * r + gauss() * 10 * spread, gauss() * thickness * (1.15 - t), Math.sin(ang) * r + gauss() * 10 * spread)
      c.copy(ca).lerp(cb, u)
      const k = 0.55 + rand() * 0.45
      col.push(c.r * k, c.g * k, c.b * k)
    }
    return points(pos, col, size, opacity)
  }
  const arms = spiral({ count: 8000, thickness: 46, a: '#ffd9c2', b: '#7d5a6b', size: 9, opacity: 0.55, span: [0.16, 1] })
  arms.add(
    spiral({ count: 2500, thickness: 8, a: '#fff0d8', b: '#ff9a4d', size: 5, opacity: 0.75, span: [0.05, 0.16], spread: 0.8 }),
    spiral({ count: 4000, thickness: 26, a: '#ff9a4d', b: '#ffd9c2', size: 7, opacity: 0.6, span: [0.12, 0.34], spread: 2 }))
  scene.add(arms, glow(0xffb27a, 1100, 0.07))

  const hole = new THREE.Group()
  hole.add(new THREE.Mesh(new THREE.SphereGeometry(52, 48, 32), new THREE.MeshBasicMaterial({ color: 0x000000 })))
  const uniforms = { uTime: { value: 0 } }
  const lens = new THREE.Mesh(new THREE.PlaneGeometry(52 * 6.4, 52 * 6.4), new THREE.ShaderMaterial({
    uniforms, vertexShader: HORIZON_VERT, fragmentShader: HORIZON_FRAG, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }))
  lens.renderOrder = 2
  hole.add(lens)
  const pos = [], col = [], hot = new THREE.Color('#fff3dc'), mid = new THREE.Color('#ffa24a'), cold = new THREE.Color('#b8322f'), c = new THREE.Color()
  for (let i = 0; i < 6000; i++) {
    const t = Math.pow(rand(), 1.6), r = 72 + t * 128, a = rand() * Math.PI * 2
    pos.push(Math.cos(a) * r, gauss() * 3 * (0.4 + t), Math.sin(a) * r)
    if (t < 0.35) c.copy(hot).lerp(mid, t / 0.35); else c.copy(mid).lerp(cold, (t - 0.35) / 0.65)
    const k = 0.6 + rand() * 0.4
    col.push(c.r * k, c.g * k, c.b * k)
  }
  const disk = points(pos, col, 4.2, 0.85)
  const band = new THREE.Mesh(new THREE.RingGeometry(64, 210, 128, 1), new THREE.ShaderMaterial({
    uniforms: { uIn: { value: 64 }, uOut: { value: 210 }, uTime: uniforms.uTime, uFade: { value: 1 } }, vertexShader: BAND_VERT, fragmentShader: BAND_FRAG,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide }))
  band.rotation.x = -Math.PI / 2
  disk.add(band)
  const tilted = new THREE.Group()
  tilted.rotation.set(0.1, 0, 0.05)
  tilted.add(disk)
  hole.add(tilted, glow(0xff8a3d, 440, 0.18))
  scene.add(hole)

  const composer = new EffectComposer(renderer)
  composer.addPass(new RenderPass(scene, camera))
  const bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.7, 0.5, 0.55)
  composer.addPass(bloom)

  // dolly: 0 the usual view (hole off centre), 1 at dollyEnd from the hole (centred; 60: inside the horizon, where the
  // view transition dives in and emerges from).
  let dolly = 0, dollyEnd = 60, W = 1, H = 1
  const aim = () => {
    const [x, y] = offset(W, H)
    camera.zoom = zoom(W, H)
    camera.setViewOffset(W, H, x * (1 - dolly), y * (1 - dolly), W, H)
    camera.updateProjectionMatrix()
  }
  const resize = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight
    if (!w || !h) return
    W = w; H = h
    renderer.setSize(w, h, false)
    composer.setSize(w, h)
    camera.aspect = w / h
    aim()
  }
  let t = 0
  const q = new THREE.Quaternion()
  // dt: seconds since the last frame (0: a still frame).
  const render = (dt) => {
    t += dt
    uniforms.uTime.value = t
    disk.rotation.y += dt * 0.35
    arms.rotation.y += dt * 0.012
    // Diving: the Galaxy intro's path, from this view into the horizon (log distance, a swing round, down to the disk).
    const e = dolly < 0.5 ? 4 * dolly ** 3 : 1 - Math.pow(-2 * dolly + 2, 3) / 2
    const th = 0.7 + Math.sin(t * 0.05) * 0.08 + 1.6 * e
    const r = 657 * Math.pow(dollyEnd / 657, e), phi = 1.34 + (1.2 - 1.34) * e // 657, 1.34: the usual (640, 150) view
    camera.position.set(Math.cos(th) * Math.sin(phi) * r, Math.cos(phi) * r, Math.sin(th) * Math.sin(phi) * r)
    camera.lookAt(0, 0, 0)
    hole.getWorldQuaternion(q)
    lens.quaternion.copy(q.invert()).multiply(camera.quaternion)
    composer.render()
  }
  const dispose = () => {
    scene.traverse((o) => { o.geometry?.dispose(); o.material?.dispose() })
    GLOW.dispose()
    composer.dispose?.()
    renderer.dispose()
    // No forceContextLoss: losing a context made the other (the Galaxy's) skip a frame; the browser reclaims this one.
  }
  const setDolly = (d, end = dollyEnd) => { dolly = Math.min(1, Math.max(0, d)); dollyEnd = end; aim() }
  resize()
  // Shaders compiled ahead (in parallel where supported): the first frames do not stall.
  const ready = (renderer.extensions.has('KHR_parallel_shader_compile') ? renderer.compileAsync(scene, camera) : Promise.resolve(renderer.compile(scene, camera))).catch(() => {})
  return { resize, render, dispose, setDolly, ready }
}
