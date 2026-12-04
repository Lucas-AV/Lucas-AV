"""Fetch GitHub activity via GraphQL and derive panel stats (data layer only)."""
import argparse, json, os, sys
import urllib.request
from pathlib import Path

from tools import build_assets as ba
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Sao_Paulo")
except Exception:  # tzdata missing (Windows); Brazil has no DST
    TZ = timezone(timedelta(hours=-3))

API = "https://api.github.com/graphql"
PROJECT_REPOS = {
    "ticketz": ("Lucas-AV/ticketz",),
    "confereai": ("Lucas-AV/ConfereAI",),
    "carristas": ("farraleo/carristas", "farraleo/carristaspainel"),
    "packtrack": ("Lucas-AV/PackTrack",),
    "nova": ("Lucas-AV/nova-workspace",),
    "runic": ("Lucas-AV/runic",),
    "syntonia": ("Lucas-AV/SyntonIA",),
}
IGNORED_LANGUAGES = {"HTML", "CSS", "SCSS", "Jupyter Notebook", "Makefile", "Dockerfile", "Shell", "Batchfile",
                     "PowerShell", "ShaderLab", "GLSL", "HLSL", "Blade"}
MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

Q_MAIN = """query($from:DateTime!,$to:DateTime!){viewer{id
contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}
year:contributionsCollection(from:$from,to:$to){totalCommitContributions}}}"""
Q_REPO = """query($owner:String!,$name:String!,$since:GitTimestamp!,$id:ID!){repository(owner:$owner,name:$name){
pushedAt primaryLanguage{name}languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}
defaultBranchRef{target{... on Commit{history(since:$since,author:{id:$id}){totalCount}}}}}}"""


def _gql(token, query, variables):
    req = urllib.request.Request(
        API, data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def fetch(token, now):
    since = (now - timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
    langs = {}  # languages come only from the featured PROJECT_REPOS
    start = datetime(now.astimezone(TZ).year, 1, 1, tzinfo=TZ).astimezone(timezone.utc)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    res = _gql(token, Q_MAIN, {"from": start.strftime(fmt), "to": now.strftime(fmt)})
    if res.get("errors") or not res.get("data"):
        raise RuntimeError("GraphQL main query failed")
    v = res["data"]["viewer"]
    uid, cal = v["id"], []
    for w in v["contributionsCollection"]["contributionCalendar"]["weeks"]:
        cal += [{"date": d["date"], "count": d["contributionCount"]} for d in w["contributionDays"]]
    repos = {}
    for full in [r for rs in PROJECT_REPOS.values() for r in rs]:
        owner, name = full.split("/")
        try:
            res = _gql(token, Q_REPO, {"owner": owner, "name": name, "since": since, "id": uid})
            r = (res.get("data") or {}).get("repository")
            if res.get("errors") or not r:
                repos[full] = None
                continue
            for e in (r.get("languages") or {}).get("edges") or []:
                langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
            tgt = (r.get("defaultBranchRef") or {}).get("target") or {}
            repos[full] = {"commits": (tgt.get("history") or {}).get("totalCount", 0),
                           "pushed_at": r["pushedAt"],
                           "language": (r.get("primaryLanguage") or {}).get("name")}
        except Exception:  # one repo failing must not kill the run (never log the token)
            repos[full] = None
    return {"calendar": cal, "languages": langs, "repos": repos,
            "year_commits": v["year"]["totalCommitContributions"]}


def derive(raw, today):
    counts = {c["date"]: c["count"] for c in raw["calendar"]}
    days = [today - timedelta(days=i) for i in range(364, -1, -1)]
    series = [counts.get(d.isoformat(), 0) for d in days]
    longest = run = 0
    for c in series:
        run = run + 1 if c else 0
        longest = max(longest, run)
    i = len(series) - 1 if series[-1] else len(series) - 2
    cur = 0
    while i >= 0 and series[i]:
        cur += 1
        i -= 1
    months = []
    for k in range(11, -1, -1):
        y, m = divmod(today.year * 12 + today.month - 1 - k, 12)
        months.append({"label": MONTHS[m], "count": sum(
            counts.get(d.isoformat(), 0) for d in days if (d.year, d.month) == (y, m + 1))})
    kept = {n: b for n, b in raw["languages"].items() if n not in IGNORED_LANGUAGES}
    total_b = sum(kept.values()) or 1
    top = sorted(kept.items(), key=lambda kv: -kv[1])[:6]
    langs = [{"name": n, "pct": round(b * 100 / total_b, 1)} for n, b in top]
    rest = round((total_b - sum(b for _, b in top)) * 100 / total_b, 1) if kept else 0
    if rest > 0:
        langs.append({"name": "Outras", "pct": rest})
    projects = {}
    for key, names in PROJECT_REPOS.items():
        rs = [raw["repos"].get(n) for n in names]
        rs = [r for r in rs if r]
        if not rs:
            projects[key] = None
            continue
        last = max(datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00")) for r in rs)
        projects[key] = {"commits": sum(r["commits"] for r in rs),
                         "last": last.astimezone(TZ).strftime("%d/%m"),
                         "language": rs[0]["language"]}
    return {"total": sum(series), "current_streak": cur, "longest_streak": longest,
            "active_days": sum(1 for c in series if c), "days": 365, "months": months,
            "year": today.year, "year_commits": raw["year_commits"],
            "languages": langs,
            "projects": projects}


# ---- rendering ----
W = 880


def fmt_int(n):
    return f"{n:,}".replace(",", ".")


def _ember(pal, n):
    """n colours from accent towards faint, stopping short of it (faint is reserved for Outras)."""
    a, b = (tuple(int(pal[k][i:i + 2], 16) for i in (1, 3, 5)) for k in ("accent", "faint"))
    return ["#%02x%02x%02x" % tuple(round(x + (y - x) * i / n) for x, y in zip(a, b)) for i in range(n)]


def _banner(stats, pal):
    eyebrow, name = "ENGENHEIRO DE SOFTWARE & IA · BRASÍLIA", "Lucas Alves Vilela"
    line = f"Painel de atividade · atualizado em {stats['updated']}"
    body = (f'<defs><radialGradient id="g" cx="0%" cy="0%" r="80%"><stop offset="0" stop-color="{pal["accent"]}" stop-opacity="{pal["glow"]}"/>'
            f'<stop offset="1" stop-color="{pal["accent"]}" stop-opacity="0"/></radialGradient></defs>'
            f'<rect width="{W}" height="200" rx="12" fill="url(#g)"/>'
            + ba._t(32, 66, eyebrow, "Inter", 11, pal["accent"], 500, ' letter-spacing="0.16em"')
            + ba._t(32, 118, name, "Fraunces", 48, pal["ink"])
            + f'<rect x="32" y="138" width="36" height="2" rx="1" fill="{pal["accent"]}"/>'
            + ba._t(32, 166, line, "Inter", 14, pal["dim"]))
    return ba.card_svg(W, 200, body, eyebrow + name + line, pal)


def _dias(n, rest):
    return ("dia " if n == 1 else "dias ") + rest


def _kpi(value, label, pal):
    w = 214  # 4 cards + 3 gaps of 8px = 880
    body = (ba._t(16, 48, value, "Fraunces", 30, pal["accent_strong"])
            + ba._t(16, 72, label, "Inter", 12, pal["ink"], 500))
    return ba.card_svg(w, 96, body, value + label, pal)


def _months(months, pal):
    top = max(m["count"] for m in months) or 1
    slot, bw, base, maxh = (W - 48) / 12, 36, 140, 84
    body = ba._t(24, 28, "CONTRIBUIÇÕES POR MÊS", "Inter", 9.5, pal["faint"], 500, ' letter-spacing="0.16em"')
    txt = "CONTRIBUIÇÕES POR MÊS"
    for i, m in enumerate(months):
        dim = "" if m["count"] else ' fill-opacity=".35"'
        cx, h = 24 + slot * i + slot / 2, max(2, round(m["count"] * maxh / top))
        body += (f'<rect x="{cx - bw / 2:.1f}" y="{base - h}" width="{bw}" height="{h}" rx="4" fill="{pal["accent"]}"'
                 f'{dim}/>'
                 + ba._t(f"{cx:.1f}", base - h - 7, fmt_int(m["count"]), "Inter", 11, pal["ink"], 500, ' text-anchor="middle"')
                 + ba._t(f"{cx:.1f}", base + 20, m["label"], "Inter", 11, pal["faint"], 400, ' text-anchor="middle"'))
        txt += fmt_int(m["count"]) + m["label"]
    return ba.card_svg(W, 170, body, txt, pal)


def _languages(langs, pal):
    named = [l for l in langs if l["name"] != "Outras"]
    cols = _ember(pal, len(named)) + [pal["faint"]] * (len(langs) - len(named))
    shown = sum(l["pct"] for l in langs) or 1
    x0, bw = 24, W - 48
    body = ba._t(24, 28, "LINGUAGENS NOS PROJETOS EM DESTAQUE", "Inter", 9.5, pal["faint"], 500, ' letter-spacing="0.16em"')
    body += f'<clipPath id="c"><rect x="{x0}" y="42" width="{bw}" height="14" rx="7"/></clipPath><g clip-path="url(#c)">'
    x, txt = x0, "LINGUAGENS NOS PROJETOS EM DESTAQUE"
    for l, c in zip(langs, cols):
        w = bw * l["pct"] / shown
        body += f'<rect x="{x:.2f}" y="42" width="{w + .5:.2f}" height="14" fill="{c}"/>'
        x += w
    body += "</g>"
    for i, (l, c) in enumerate(zip(langs, cols)):
        lx, ly = 24 + (i % 3) * 280, 90 + (i // 3) * 26
        label = f"{l['name']} " + f"{l['pct']:.1f}%".replace(".", ",")
        body += f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{c}"/>' + ba._t(lx + 18, ly, label, "Inter", 12.5, pal["ink"])
        txt += label
    return ba.card_svg(W, 90 + 26 * ((len(langs) - 1) // 3) + 24, body, txt, pal)


def _project_metric(p, live):
    return f"{fmt_int(live['commits'])} commits em 12 meses · ativo em {live['last']}" if live else p["metric"]


def render(stats, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for suffix, pal in (("", ba.DARK), ("-light", ba.LIGHT)):
        jobs = [("banner", _banner(stats, pal))]
        jobs += [(f"heading-{n}", ba.heading_svg(t, pal)) for n, t in (
            ("atividade", "Atividade"), ("ritmo", "Ritmo mensal"), ("linguagens", "Linguagens"), ("projetos", "Projetos"))]
        jobs += [(f"kpi-{n}", _kpi(v, l, pal)) for n, v, l in (
            ("total", fmt_int(stats["total"]), "contribuições em 12 meses"),
            ("streak", fmt_int(stats["current_streak"]), _dias(stats["current_streak"], "de sequência atual")),
            ("longest", fmt_int(stats["longest_streak"]), _dias(stats["longest_streak"], "na maior sequência")),
            ("active", f"{stats['active_days']}/{stats['days']}", "dias ativos no ano"))]
        jobs.append(("kpi-year", ba.kpi_svg("GITHUB", f"{fmt_int(stats['year_commits'])} commits", f"em {stats['year']}",
                                            "públicos e privados · atualizado a cada 3h", False, pal)))
        jobs += [("months", _months(stats["months"], pal)), ("languages", _languages(stats["languages"], pal))]
        for p in ba.CONTENT["projects"]:
            args = [p[f] for f in ("kicker", "name", "desc", "metric", "stack", "cta", "large")]
            args[3] = _project_metric(p, stats["projects"].get(p["key"]))
            jobs.append((p["file"], ba.project_svg(*args, pal)))
        for name, svg in jobs:
            f = out_dir / f"{name}{suffix}.svg"
            f.write_text(svg, encoding="utf-8")
            paths.append(f)
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ba.ROOT / "assets" / "b"))
    out = Path(ap.parse_args(argv).out)
    now = datetime.now(timezone.utc)
    today = now.astimezone(TZ).date()
    f = out / "stats.json"
    old = {}
    if f.exists():
        try:
            old = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:  # corrupt file: regenerate
            pass
        if not isinstance(old, dict):
            old = {}
    raw = fetch(os.environ["GH_TOKEN"], now)
    missing = [n for n, r in raw["repos"].items() if r is None]
    if missing and old:  # never overwrite good data with a partial fetch
        raise RuntimeError("repo fetch incomplete: " + ", ".join(missing))
    stats = derive(raw, today)
    stats["updated"] = today.strftime("%d/%m/%Y")
    if old:
        if {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in stats.items() if k != "updated"}:
            print("unchanged")
            return 0
    out.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(stats, sort_keys=True, indent=2, ensure_ascii=False), encoding="utf-8")
    for p in render(stats, out):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
