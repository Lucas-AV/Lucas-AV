"""Fetch GitHub activity via GraphQL and derive panel stats (data layer only)."""
import json
import urllib.request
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
MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

Q_MAIN = """query($after:String){viewer{id
contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}
repositories(ownerAffiliations:[OWNER,COLLABORATOR,ORGANIZATION_MEMBER],isFork:false,first:100,after:$after){
pageInfo{hasNextPage endCursor}nodes{languages(first:10){edges{size node{name}}}}}}}"""
Q_REPO = """query($owner:String!,$name:String!,$since:GitTimestamp!,$id:ID!){repository(owner:$owner,name:$name){
pushedAt primaryLanguage{name}defaultBranchRef{target{... on Commit{history(since:$since,author:{id:$id}){totalCount}}}}}}"""


def _gql(token, query, variables):
    req = urllib.request.Request(
        API, data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def fetch(token, now):
    since = (now - timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cal, langs, after, uid = [], {}, None, None
    while True:
        res = _gql(token, Q_MAIN, {"after": after})
        if res.get("errors") or not res.get("data"):
            raise RuntimeError("GraphQL main query failed")
        v = res["data"]["viewer"]
        if uid is None:
            uid = v["id"]
            for w in v["contributionsCollection"]["contributionCalendar"]["weeks"]:
                cal += [{"date": d["date"], "count": d["contributionCount"]} for d in w["contributionDays"]]
        for n in v["repositories"]["nodes"]:
            for e in n["languages"]["edges"]:
                langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
        pi = v["repositories"]["pageInfo"]
        if not pi["hasNextPage"]:
            break
        after = pi["endCursor"]
    repos = {}
    for full in [r for rs in PROJECT_REPOS.values() for r in rs]:
        owner, name = full.split("/")
        try:
            res = _gql(token, Q_REPO, {"owner": owner, "name": name, "since": since, "id": uid})
            r = (res.get("data") or {}).get("repository")
            if res.get("errors") or not r:
                repos[full] = None
                continue
            tgt = (r.get("defaultBranchRef") or {}).get("target") or {}
            repos[full] = {"commits": (tgt.get("history") or {}).get("totalCount", 0),
                           "pushed_at": r["pushedAt"],
                           "language": (r.get("primaryLanguage") or {}).get("name")}
        except Exception:  # one repo failing must not kill the run (never log the token)
            repos[full] = None
    return {"calendar": cal, "languages": langs, "repos": repos}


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
    total_b = sum(raw["languages"].values()) or 1
    top = sorted(raw["languages"].items(), key=lambda kv: -kv[1])[:6]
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
            "languages": [{"name": n, "pct": round(b * 100 / total_b, 1)} for n, b in top],
            "projects": projects}
