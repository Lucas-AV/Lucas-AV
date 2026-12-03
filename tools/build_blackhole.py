"""Animated black-hole contribution graph (pure CSS SVG, works inside <img>) for README variant A."""
import argparse, math, os, sys
from datetime import date, datetime
from pathlib import Path

from tools.build_stats import fetch, TZ

CELL, GAP, PAD = 22, 6, 20
STEP = CELL + GAP
W, H = 1520, 230
BH_PASS, BH_LOOP = 12.0, 14.5
R = 40
MAX_DAYS = 371
FLIGHT_STOPS = [.12, .25, .38, .5, .62, .74, .8, .84, .88, .92, .96, 1.0]

DARK = dict(dots=["#161b22", "#3a2a20", "#7a4a26", "#c8743a", "#ffb066"],
            disk=["#ffcf94", "#ffb066", "#c8743a"], core="#000000")
LIGHT = dict(dots=["#ebedf0", "#f6d5b8", "#e9a46a", "#d26d2a", "#bc4c00"],
             disk=["#ffb066", "#e07a2e", "#bc4c00"], core="#0d1117")


def levels(counts):
    nz = sorted(c for c in counts if c > 0)
    if not nz:
        return [0] * len(counts)
    t = [nz[int(p * (len(nz) - 1))] for p in (.25, .5, .75)]
    return [0 if c == 0 else 1 if c <= t[0] else 2 if c <= t[1] else 3 if c <= t[2] else 4 for c in counts]


def hole_at(t):
    return W * .12 + W * .76 * min(t / BH_PASS, 1), H / 2 + math.sin(t * 1.1) * 16


def flights(counts, seed=7):
    """One dict per lit cell. launch/dur in seconds of the loop; x,y = cell top-left."""
    lv, out = levels(counts), []
    for i, c in enumerate(counts):
        seed = (seed * 16807) % 2147483647; r = seed / 2147483647
        seed = (seed * 16807) % 2147483647; side = -1 if seed / 2147483647 < .5 else 1
        seed = (seed * 16807) % 2147483647; dur = 1.1 + seed / 2147483647 * .9
        if not lv[i]:
            continue
        x, y = PAD + (i // 7) * STEP, PAD + (i % 7) * STEP
        launch = (x + CELL / 2) / W * BH_PASS * .92 - 1.6 + r * 2.2
        launch = max(launch, .3 + r * .5)  # seam: everything is at rest at t=0
        dur = max(.2, min(dur, BH_PASS + .5 - launch))  # end before the hole is gone
        out.append(dict(x=x, y=y, level=lv[i], launch=launch, dur=dur, side=side))
    return out


def _n(v, d=1):
    s = f"{v:.{d}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _pct(t):
    return _n(t / BH_LOOP * 100, 2) + "%"


def _tf(dx, dy, deg, s):
    return f"translate({_n(dx)}px,{_n(dy)}px) rotate({_n(deg, 0)}deg) scale({_n(s, 2)})"


REST = "transform:translate(0px,0px) rotate(0deg) scale(1);opacity:1"


def _block_frames(i, f):
    cx, cy = f["x"] + CELL / 2, f["y"] + CELL / 2
    fr = [f"0%,{_pct(f['launch'])}{{{REST}}}"]
    for pr in FLIGHT_STOPS:
        hx, hy = hole_at(f["launch"] + pr * f["dur"])
        e = pr ** 3
        dx, dy = hx - cx, hy - cy
        ln = math.hypot(dx, dy) or 1
        bend = f["side"] * math.sin(math.pi * pr) * min(ln * .35, 90)
        x, y = cx + dx * e - dy / ln * bend, cy + dy * e + dx / ln * bend
        if pr > .8:
            q = (pr - .8) / .2
            a = q * math.pi * 1.6
            ox, oy = x - hx, y - hy
            x = hx + (ox * math.cos(a) - oy * math.sin(a)) * (1 - q)
            y = hy + (ox * math.sin(a) + oy * math.cos(a)) * (1 - q)
        s = 1 - pr ** 2.2 * .9
        op = 1 - pr ** 3 * .7
        fr.append(f"{_pct(f['launch'] + pr * f['dur'])}{{transform:{_tf(x - cx, y - cy, math.degrees(pr * f['side'] * 4), s)};opacity:{_n(op, 2)}}}")
    end = f["launch"] + f["dur"]
    gone = f"transform:{_tf(0, 0, 0, 0)};opacity:0"
    fr.append(f"{_pct(end + .05)}{{{gone}}}")
    if end + .05 < BH_PASS + .6:
        fr.append(f"{_pct(BH_PASS + .6)}{{{gone}}}")
    fr.append(f"100%{{{REST}}}")
    return f"@keyframes k{i}{{{''.join(fr)}}}"


def _hole_frames():
    ts = sorted({round(i * .4, 1) for i in range(32)} | {0.5, BH_PASS, BH_PASS + .6, BH_LOOP})
    ts = [t for t in ts if t <= BH_PASS + .6] + [BH_LOOP]
    fr = []
    for t in ts:
        hx, hy = hole_at(min(t, BH_PASS + .6))
        op = 0 if t >= BH_PASS + .6 else 1 - (t - BH_PASS) / .6 if t > BH_PASS else min(1, t / .5)
        fr.append(f"{_pct(t)}{{transform:translate({_n(hx)}px,{_n(hy)}px);opacity:{_n(op, 2)}}}")
    return "@keyframes hole{" + "".join(fr) + "}"


def _arc(r):
    return f"M{_n(r)} 0A{_n(r)} {_n(r)} 0 1 1 {_n(r * math.cos(1.75 * math.pi))} {_n(r * math.sin(1.75 * math.pi))}"


def svg(counts, pal, seed=7):
    fl = flights(counts, seed)
    d, dk = pal["disk"], pal["dots"]
    css = [".l0{fill:%s}.l1{fill:%s}.l2{fill:%s}.l3{fill:%s}.l4{fill:%s}" % tuple(dk),
           ".b{animation:14.5s linear infinite;transform-box:fill-box;transform-origin:center}",
           ".h{transform:translate(760px,115px);animation:hole 14.5s linear infinite}",
           ".s{animation:spin 3.625s linear infinite}",
           "@keyframes spin{to{transform:rotate(360deg)}}",
           _hole_frames()]
    css += [_block_frames(i, f) for i, f in enumerate(fl)]
    css.append("@media (prefers-reduced-motion:reduce){.b,.h,.s{animation:none!important}}")
    bg = "".join(f'<rect class="l0" x="{PAD + (i // 7) * STEP}" y="{PAD + (i % 7) * STEP}" width="{CELL}" height="{CELL}" rx="5"/>'
                 for i in range(len(counts)))
    blocks = "".join(f'<rect class="b l{f["level"]}" x="{f["x"]}" y="{f["y"]}" width="{CELL}" height="{CELL}" rx="5" style="animation-name:k{i}"/>'
                     for i, f in enumerate(fl))
    disk = "".join(f'<path d="{_arc(R * (1.05 + a * .28))}" fill="none" stroke="{d[a]}" stroke-width="{7 - a * 2}" opacity="{_n(.85 - a * .2, 2)}"/>'
                   for a in range(3))
    hole = (f'<g class="h"><circle r="{_n(R * 2.3)}" fill="url(#halo)"/>'
            f'<g transform="rotate(-20.05) scale(1 .32)"><g class="s">{disk}</g></g>'
            f'<circle r="{_n(R * .62, 2)}" fill="{pal["core"]}"/>'
            f'<circle r="{_n(R * .66, 2)}" fill="none" stroke="{d[0]}" stroke-width="2.5"/></g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<title>Gráfico de contribuições engolido por um buraco negro</title>'
            f'<defs><radialGradient id="halo" r=".5"><stop offset="0" stop-color="{d[1]}" stop-opacity=".4"/>'
            f'<stop offset=".217" stop-color="{d[1]}" stop-opacity=".4"/><stop offset="1" stop-color="{d[1]}" stop-opacity="0"/></radialGradient></defs>'
            f'<style>{"".join(css)}</style>{bg}{blocks}{hole}</svg>')


def calendar_counts(cal, today):
    days = [c for c in cal if date.fromisoformat(c["date"]) <= today][-MAX_DAYS:]
    while days and date.fromisoformat(days[0]["date"]).weekday() != 6:  # column 0 starts on Sunday
        days.pop(0)
    return [c["count"] for c in days]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="assets/a")
    a = ap.parse_args(argv)
    now = datetime.now(TZ)
    counts = calendar_counts(fetch(os.environ["GH_TOKEN"], now)["calendar"], now.date())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, pal in (("blackhole.svg", DARK), ("blackhole-light.svg", LIGHT)):
        (out / name).write_text(svg(counts, pal), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
