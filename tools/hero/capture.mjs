// Records tools/hero/page.html frame by frame: node tools/hero/capture.mjs <outDir> [--frames N] [--fps F]
// Env: PUPPETEER_CORE (path to puppeteer-core), EDGE (browser exe), THREE_DIR (default: the portfolio's node_modules/three).
// Each frame advances the black hole by exactly 1/F s (no rAF), so the result does not depend on render speed.
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createRequire } from 'node:module'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const THREE_DIR = process.env.THREE_DIR ?? path.resolve(HERE, '../../../Lucas-AV.github.io/node_modules/three')
const EDGE = process.env.EDGE ?? 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const args = process.argv.slice(2)
const opt = (name, def) => { const i = args.indexOf(name); return i >= 0 ? Number(args[i + 1]) : def }
const outDir = args[0]
const fps = opt('--fps', 15)
const frames = opt('--frames', 8 * fps + 15) // 8 s plus the 15 frames assemble.py crossfades away
if (!outDir) { console.error('usage: capture.mjs <outDir> [--frames N] [--fps F]'); process.exit(1) }
fs.mkdirSync(outDir, { recursive: true })

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript' }
const server = http.createServer((req, res) => {
  const url = decodeURIComponent(new URL(req.url, 'http://x').pathname)
  const file = url.startsWith('/three/') ? path.join(THREE_DIR, url.slice(7)) : path.join(HERE, url === '/' ? 'page.html' : url)
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); return res.end() }
    res.writeHead(200, { 'content-type': TYPES[path.extname(file)] ?? 'application/octet-stream' })
    res.end(data)
  })
}).listen(0, '127.0.0.1')
await new Promise((r) => server.once('listening', r))

const require = createRequire(import.meta.url)
const mod = (await import(pathToFileURL(require.resolve(process.env.PUPPETEER_CORE ?? 'puppeteer-core')).href)).default
const puppeteer = mod.default ?? mod // CJS build: the instance sits on .default
const browser = await puppeteer.launch({
  executablePath: EDGE, headless: true, userDataDir: path.join(outDir, '..', 'hero-edge-profile'),
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--hide-scrollbars'],
})
try {
  const page = await browser.newPage()
  page.on('pageerror', (e) => console.error('page error:', e.message))
  await page.setViewport({ width: 880, height: 280, deviceScaleFactor: 2 })
  await page.goto(`http://127.0.0.1:${server.address().port}/`, { waitUntil: 'networkidle0' })
  await page.waitForFunction('window.bd', { timeout: 120000 })
  const missing = await page.evaluate(() => ['Fraunces', 'Inter'].filter((fam) => ![...document.fonts].some((f) => f.family.replace(/"/g, '') === fam && f.status === 'loaded')))
  if (missing.length) throw new Error(`font faces not loaded: ${missing.join(', ')}`)
  await page.evaluate(() => window.bd.render(0))
  for (let i = 0; i < frames; i++) {
    if (i) await page.evaluate((dt) => window.bd.render(dt), 1 / fps)
    await page.screenshot({ path: path.join(outDir, `frame-${String(i).padStart(4, '0')}.png`) })
    if (i % 15 === 0) console.log(`frame ${i}/${frames}`)
  }
} finally {
  await browser.close()
  server.close()
}
