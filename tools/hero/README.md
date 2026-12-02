# Hero recording

`assets/a/hero.webp` is the portfolio's real black hole (`Lucas-AV.github.io/src/galaxy/backdrop.js`), recorded
frame by frame with the hero text baked in.

- `backdrop-seeded.js`, `shaders.js`: copies of the portfolio's `src/galaxy/backdrop.js` and `shaders.js` with
  `Math.random` swapped for the seeded `seed.js` (same particles every run) and rendered at the device pixel ratio.
  Re-copy them if the portfolio's black hole changes.
- `page.html`: 880×280 canvas + text; recorded at deviceScaleFactor 2 (1760×560).
- `capture.mjs`: serves this folder plus `three` (import map), drives `bd.render(1/fps)` per frame in headless Edge
  (SwiftShader WebGL) and writes `frame-0000.png…`. Default 135 frames at 15 fps (8 s + 15 crossfade frames).
- `assemble.py`: crossfades the last 15 frames into the first 15 and writes the looping WebP (quality 80, method 6; 3.3 MB).

Re-record (from the repo root; needs Node, puppeteer-core, Edge, the portfolio's `node_modules`, Python + Pillow):

```sh
PUPPETEER_CORE=/path/to/node_modules/puppeteer-core node tools/hero/capture.mjs /tmp/hero-frames
python tools/hero/assemble.py /tmp/hero-frames assets/a/hero.webp
python -m unittest tools.test_assets.HeroTests -v
```

Env overrides: `EDGE` (browser exe), `THREE_DIR` (defaults to `../Lucas-AV.github.io/node_modules/three`). Keep frames
out of the repo. Over 5 MB: `--quality 70`, then `--quality 60`, then `--fps 12` (on both scripts), then fewer frames (6 s).
