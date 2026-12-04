import copy, json, re, tempfile, unittest, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock
from tools import build_stats as bs

RAW = json.loads((Path(__file__).parent / "fixtures" / "raw_small.json").read_text())
TODAY = date(2026, 12, 2)


class FakeResp:
    def __init__(self, body): self.body = json.dumps(body).encode()
    def read(self): return self.body
    def __enter__(self): return self
    def __exit__(self, *a): return False


class DeriveTests(unittest.TestCase):
    def setUp(self): self.d = bs.derive(RAW, TODAY)

    def test_total_counts_last_365_days(self):
        # 50 on 2025-11-10 is outside the window
        self.assertEqual(self.d["total"], 33)
        self.assertEqual(self.d["active_days"], 11)
        self.assertEqual(self.d["days"], 365)

    def test_current_streak_today_zero_counts_from_yesterday(self):
        self.assertEqual(self.d["current_streak"], 3)

    def test_current_streak_today_nonzero(self):
        raw = copy.deepcopy(RAW)
        raw["calendar"][-1]["count"] = 4
        self.assertEqual(bs.derive(raw, TODAY)["current_streak"], 4)

    def test_longest_streak_across_year_boundary(self):
        self.assertEqual(self.d["longest_streak"], 5)

    def test_months_twelve_oldest_first_labels_ptbr(self):
        m = self.d["months"]
        self.assertEqual([x["label"] for x in m],
                         ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"])
        self.assertEqual([x["count"] for x in m], [6, 0, 10, 0, 0, 10, 0, 0, 0, 0, 2, 1])

    def test_languages_top6_pct_ignores_markup_and_shell(self):
        self.assertEqual(self.d["languages"], [
            {"name": "Python", "pct": 61.5}, {"name": "TypeScript", "pct": 30.8},
            {"name": "PHP", "pct": 5.1}, {"name": "Vue", "pct": 2.1}, {"name": "Go", "pct": 0.5}])

    def test_languages_outras_closes_to_100_and_ignored_dropped(self):
        raw = copy.deepcopy(RAW)
        raw["languages"] = {f"L{i}": 100 - i for i in range(8)} | {"HTML": 5000, "Blade": 5000}
        langs = bs.derive(raw, TODAY)["languages"]
        self.assertEqual([l["name"] for l in langs], [f"L{i}" for i in range(6)] + ["Outras"])
        self.assertNotIn("HTML", [l["name"] for l in langs])
        self.assertNotIn("Blade", [l["name"] for l in langs])
        self.assertAlmostEqual(sum(l["pct"] for l in langs), 100, delta=0.2)

    def test_project_fallback_none(self):
        raw = copy.deepcopy(RAW)
        raw["repos"] = {"Lucas-AV/ConfereAI": None}
        d = bs.derive(raw, TODAY)
        self.assertIsNone(d["projects"]["confereai"])
        self.assertIsNone(d["projects"]["carristas"])

    def test_carristas_sums_repos(self):
        # latest push 2026-11-30T02:00Z = 29/11 in Sao Paulo
        self.assertEqual(self.d["projects"]["carristas"], {"commits": 65, "commits_all": 160, "last": "29/11", "language": "PHP"})
        self.assertEqual(self.d["projects"]["ticketz"], {"commits": 12, "commits_all": 70, "last": "20/11", "language": "Java"})
        self.assertIsNone(self.d["projects"]["confereai"])


class FetchTests(unittest.TestCase):
    def test_fetch_builds_query_without_network(self):
        def day(d, c): return {"date": d, "contributionCount": c}

        def edges(*pairs): return {"edges": [{"size": z, "node": {"name": n}} for n, z in pairs]}

        def fake(req, timeout=None):
            body = json.loads(req.data)
            self.assertEqual(req.get_header("Authorization"), "bearer tok")
            v = body["variables"]
            if "owner" not in v:
                self.assertNotIn("repositories", body["query"])
                self.assertEqual(v, {})  # default range = last year up to now
                return FakeResp({"data": {"viewer": {"id": "U1",
                    "contributionsCollection": {"contributionCalendar": {"weeks": [
                        {"contributionDays": [day("2026-12-01", 2), day("2026-12-02", 0)]}]}}}}})
            self.assertIn("orderBy:{field:SIZE,direction:DESC}", body["query"])
            self.assertIn("all:history(author:{id:$id}){totalCount}", body["query"])
            if v["name"] == "ticketz":
                self.assertEqual(v["id"], "U1")
                self.assertEqual(v["since"], "2025-12-02T12:00:00Z")
                return FakeResp({"data": {"repository": {"pushedAt": "2026-11-20T10:00:00Z",
                    "primaryLanguage": {"name": "Java"}, "languages": edges(("Java", 99), ("HTML", 1)),
                    "defaultBranchRef": {"target": {"history": {"totalCount": 7}, "all": {"totalCount": 70}}}}}})
            if v["name"] == "PackTrack":
                return FakeResp({"data": {"repository": {"pushedAt": "2026-11-01T10:00:00Z",
                    "primaryLanguage": None, "defaultBranchRef": None,
                    "languages": edges(("Java", 1), ("Go", 7))}}})
            return FakeResp({"data": {"repository": None}, "errors": [{"message": "not found"}]})

        now = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        with mock.patch.object(urllib.request, "urlopen", fake):
            raw = bs.fetch("tok", now)
        self.assertEqual(raw["calendar"], [{"date": "2026-12-01", "count": 2}, {"date": "2026-12-02", "count": 0}])
        self.assertEqual(raw["languages"], {"Java": 100, "HTML": 1, "Go": 7})  # only PROJECT_REPOS, summed
        self.assertEqual(raw["repos"]["Lucas-AV/ticketz"],
                         {"commits": 7, "commits_all": 70, "pushed_at": "2026-11-20T10:00:00Z", "language": "Java"})
        self.assertEqual(raw["repos"]["Lucas-AV/PackTrack"]["commits_all"], 0)
        self.assertIsNone(raw["repos"]["Lucas-AV/ConfereAI"])
        self.assertEqual(len(raw["repos"]), 8)

    def test_fetch_year_errors_raise(self):
        fake = lambda req, timeout=None: FakeResp({"errors": [{"message": "x"}], "data": None})
        now = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        with mock.patch.object(urllib.request, "urlopen", fake):
            with self.assertRaises(RuntimeError):
                bs.fetch("tok", now)


NAMES = (["banner", "months", "languages"] + [f"heading-{n}" for n in ("atividade", "ritmo", "linguagens", "projetos")]
         + [f"kpi-{n}" for n in ("total", "streak", "longest", "active", "year")]
         + [f"project-{k}" for k in ("ticketz", "confereai", "carristas", "packtrack", "nova", "runic", "syntonia")])


class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = bs.derive(RAW, TODAY)
        d["updated"] = "02/12/2026"
        d["projects"]["ticketz"] = {"commits": 37, "last": "28/11", "language": "Java"}
        d["projects"]["nova"] = {"commits": 4578, "last": "02/12", "language": "TypeScript"}
        cls.out = Path(cls.tmp.name)
        bs.render(d, cls.out)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def svg(self, name): return (self.out / f"{name}.svg").read_text(encoding="utf-8")

    def test_render_writes_dark_and_light_pairs(self):
        for n in NAMES:
            for suffix in ("", "-light"):
                self.assertTrue((self.out / f"{n}{suffix}.svg").exists(), n + suffix)

    def test_light_has_no_dark_colours(self):
        for n in NAMES:
            svg = self.svg(n + "-light").lower()
            for c in ("#161b22", "#e6edf3", "#ffcf94"):
                self.assertNotIn(c, svg, n)

    def test_no_external_urls(self):
        for n in NAMES:
            urls = re.findall(r"https?://[^\"'\s)]+", self.svg(n))
            self.assertEqual(urls, ["http://www.w3.org/2000/svg"], n)

    def test_fmt_int_ptbr(self):
        self.assertEqual(bs.fmt_int(23676), "23.676")
        self.assertEqual(bs.fmt_int(999), "999")
        self.assertEqual(bs.fmt_int(1234567), "1.234.567")

    def test_headings_have_exact_text(self):
        for n, t in (("atividade", "Atividade"), ("ritmo", "Ritmo mensal"), ("linguagens", "Linguagens"), ("projetos", "Projetos")):
            self.assertIn(f">{t}</text>", self.svg(f"heading-{n}"))

    def test_ember_ramp_never_reaches_faint(self):
        for pal in (bs.ba.DARK, bs.ba.LIGHT):
            for n in (1, 3, 6):
                ramp = bs._ember(pal, n)
                self.assertEqual(len(set(ramp)), n)
                self.assertNotIn(pal["faint"], ramp)

    def test_singular_dia_when_one(self):
        self.assertEqual(bs._dias(1, "de sequência atual"), "dia de sequência atual")
        self.assertEqual(bs._dias(30, "na maior sequência"), "dias na maior sequência")

    def test_languages_one_decimal_comma_and_outras(self):
        l = self.svg("languages")
        self.assertIn("Python 61,5%", l)
        self.assertIn("LINGUAGENS NOS PROJETOS EM DESTAQUE", l)

    def test_banner_and_kpi_text(self):
        b = self.svg("banner")
        for t in ("ENGENHEIRO DE SOFTWARE &amp; IA · BRASÍLIA", "Lucas Alves Vilela", "atualizado em 02/12/2026"):
            self.assertIn(t, b)
        self.assertIn("11/365", self.svg("kpi-active"))

    def test_kpi_year_text(self):
        s = self.svg("kpi-year")
        for x in (">33<", "contribuições nos últimos 365 dias", "GITHUB"):
            self.assertIn(x, s)

    def test_months_has_no_sum(self):
        m = self.svg("months")
        self.assertEqual(len(re.findall("<rect", m)), 1 + 12)  # card + bars

    def test_project_card_live_metric(self):
        self.assertIn("37 commits em 12 meses · ativo em 28/11", self.svg("project-ticketz"))
        self.assertIn("4.578 commits em 12 meses", self.svg("project-nova"))

    def test_project_card_fallback_static_metric(self):
        self.assertIn("~975 testes · LLM local", self.svg("project-confereai"))


FULL = copy.deepcopy(RAW)
FULL["repos"] = {n: {"commits": 1, "commits_all": 5, "pushed_at": "2026-11-20T10:00:00Z", "language": "Go"}
                 for rs in bs.PROJECT_REPOS.values() for n in rs}


class MainTests(unittest.TestCase):
    def run_main(self, out, raw=FULL):
        with mock.patch.object(bs, "fetch", lambda t, n: raw),                 mock.patch.dict("os.environ", {"GH_TOKEN": "x"}),                 mock.patch.object(bs, "render", return_value=[]) as r:
            return bs.main(["--out", str(out)]), r

    def test_main_skips_when_unchanged(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            today = datetime.now(timezone.utc).astimezone(bs.TZ).date()
            d = bs.derive(FULL, today)
            (out / "stats.json").write_text(json.dumps({**d, "updated": "01/01/2000"}))
            rc, r = self.run_main(out)
            self.assertEqual(rc, 0)
            r.assert_not_called()
            self.assertIn("2000", (out / "stats.json").read_text())

    def test_main_rerenders_on_corrupt_stats_json(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            (out / "stats.json").write_text("{not json")
            rc, r = self.run_main(out)
            self.assertEqual(rc, 0)
            r.assert_called_once()

    def test_main_rerenders_on_non_dict_stats_json(self):
        for body in ("[]", "null", "5"):
            with tempfile.TemporaryDirectory() as t:
                out = Path(t)
                (out / "stats.json").write_text(body)
                rc, r = self.run_main(out)
                self.assertEqual(rc, 0)
                r.assert_called_once()

    def test_main_partial_fetch_keeps_old_stats(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            (out / "stats.json").write_text(json.dumps({"total": 5}))
            with self.assertRaisesRegex(RuntimeError, "repo fetch incomplete: Lucas-AV/ConfereAI"):
                self.run_main(out, RAW)
            self.assertEqual(json.loads((out / "stats.json").read_text()), {"total": 5})

    def test_main_first_run_allows_partial_fetch(self):
        with tempfile.TemporaryDirectory() as t:
            rc, r = self.run_main(Path(t), RAW)
            self.assertEqual(rc, 0)
            r.assert_called_once()

    def test_main_fetch_failure_keeps_old_stats_and_skips_render(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            (out / "stats.json").write_text(json.dumps({"total": 5}))
            with mock.patch.object(bs, "fetch", side_effect=RuntimeError("boom")),                     mock.patch.dict("os.environ", {"GH_TOKEN": "x"}),                     mock.patch.object(bs, "render") as r:
                with self.assertRaises(RuntimeError):
                    bs.main(["--out", str(out)])
            r.assert_not_called()
            self.assertEqual(json.loads((out / "stats.json").read_text()), {"total": 5})

    def test_main_writes_when_only_commits_all_changed(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            today = datetime.now(timezone.utc).astimezone(bs.TZ).date()
            d = bs.derive(FULL, today)
            k = next(k for k, v in d["projects"].items() if v)
            d["projects"][k]["commits_all"] -= 1
            (out / "stats.json").write_text(json.dumps({**d, "updated": "01/01/2000"}))
            rc, r = self.run_main(out)
            self.assertEqual(rc, 0)
            r.assert_called_once()
            self.assertEqual(json.loads((out / "stats.json").read_text())["projects"][k]["commits_all"],
                             d["projects"][k]["commits_all"] + 1)

    def test_main_writes_when_changed(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            (out / "stats.json").write_text(json.dumps({"total": -1}))
            rc, r = self.run_main(out)
            self.assertEqual(rc, 0)
            r.assert_called_once()
            self.assertNotEqual(json.loads((out / "stats.json").read_text())["total"], -1)


ROOT = Path(__file__).resolve().parent.parent


def _b_md():
    return "\n".join((ROOT / "variants" / "b.md").read_text(encoding="utf-8").splitlines())


class VariantBTests(unittest.TestCase):
    def test_variant_b_pictures_have_light_sources(self):
        t = _b_md()
        found = list(re.finditer(r'<img src="assets/(a|b)/([\w-]+)\.svg"', t))
        self.assertGreater(len(found), 20)
        for m in found:
            d, name = m.groups()
            want = f'<picture>\n<source media="(prefers-color-scheme: light)" srcset="assets/{d}/{name}-light.svg">\n{m.group(0)}'
            self.assertIn(want, t, name)
            self.assertTrue((ROOT / "assets" / d / f"{name}-light.svg").exists(), name)

    def test_variant_b_order(self):
        t = _b_md()
        order = ["assets/b/banner.svg", "assets/a/pill-portfolio.svg", "assets/b/heading-atividade.svg",
                 "assets/b/kpi-total.svg", "assets/b/kpi-active.svg", "assets/b/heading-ritmo.svg",
                 "assets/b/months.svg", "assets/b/heading-linguagens.svg", "assets/b/languages.svg",
                 "assets/b/heading-projetos.svg", "assets/b/project-ticketz.svg", "assets/b/project-syntonia.svg",
                 "github-contribution-grid-snake.svg", "assets/a/cta.svg"]
        pos = [t.index(o) for o in order]
        self.assertEqual(pos, sorted(pos))

    def test_workflow_has_write_permission_and_secret(self):
        y = (ROOT / ".github" / "workflows" / "stats.yml").read_text(encoding="utf-8")
        for s in ("contents: write", "secrets.MY_GITHUB_TOKEN", 'cron: "30 */3 * * *"'):
            self.assertIn(s, y)

    def test_readme_a_has_four_kpis_at_24pct(self):
        for f in ("README.md", "variants/a.md"):
            t = (ROOT / f).read_text(encoding="utf-8")
            for s in ("assets/b/kpi-year.svg", "assets/b/kpi-year-light.svg"):
                self.assertIn(s, t, f)
            kpis = re.findall(r'<img src="assets/[ab]/kpi-[\w-]+\.svg" width="(\d+%)"', t)
            self.assertEqual(kpis, ["24%"] * 4, f)
            self.assertNotIn("4º destaque", t, f)


if __name__ == "__main__":
    unittest.main()
