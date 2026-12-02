import base64, io, json, re, tempfile, unittest
from pathlib import Path
from fontTools.ttLib import TTFont
from tools.build_assets import CONTENT, DESC_WRAP, ROOT, build, font_css, kpi_svg, wrap

WANT = {"pill-portfolio", "pill-cv", "pill-linkedin", "pill-email",
        "kpi-carristas-tasks", "kpi-confereai", "kpi-carristas-api"}
WANT_A2 = {f"project-{k}" for k in ("ticketz", "confereai", "carristas", "packtrack", "nova", "runic", "syntonia")} | {
    "timeline", "stack", "cta", "heading-projetos", "heading-trajetoria", "heading-stack"}


def cmaps(css):
    out = []
    for b in re.findall(r"data:font/woff;base64,([A-Za-z0-9+/=]+)", css):
        out.append({chr(c) for c in TTFont(io.BytesIO(base64.b64decode(b))).getBestCmap()})
    return out


class AssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.paths = build(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_build_writes_pills_and_kpis(self):
        self.assertTrue(WANT <= {p.stem for p in self.paths})

    def test_primary_pill_is_ember(self):
        svg = next(p for p in self.paths if p.stem == "pill-portfolio").read_text(encoding="utf-8")
        self.assertIn('fill="#ffb066"', svg.split("<rect", 2)[1])
        self.assertEqual(svg.count("data:font/woff"), 1)

    def test_build_writes_all_a_assets(self):
        self.assertTrue(WANT_A2 <= {p.stem for p in self.paths})

    def test_project_copy_fits(self):
        for k in CONTENT["projects"]:
            self.assertLessEqual(len(k["desc"]), 110, k["key"])
            self.assertLessEqual(len(wrap(k["desc"], 52 if k["large"] else 34)), 3, k["key"])

    def test_private_projects_link_to_portfolio(self):
        links = {k["key"]: k["link"] for k in CONTENT["projects"]}
        for key in ("nova", "runic", "carristas"):
            self.assertEqual(links[key], "https://lucas-av.github.io")

    def test_svgs_are_self_contained(self):
        for p in self.paths:
            s = p.read_text(encoding="utf-8")
            self.assertNotIn("<script", s)
            self.assertEqual(re.findall(r"http\S*", s.replace("http://www.w3.org/2000/svg", "")), [], p.name)
            self.assertIn("data:font/woff;base64,", s)

    def test_card_has_own_background(self):
        for p in self.paths:
            if p.stem.startswith(("kpi-", "project-")) or p.stem in ("timeline", "stack"):
                self.assertIn('fill="#14110e"', p.read_text(encoding="utf-8").split("<rect", 2)[1])
            elif p.stem == "cta" or p.stem.startswith("heading-"):
                self.assertIn('fill="#0e0d0b"', p.read_text(encoding="utf-8").split("<rect", 2)[1])

    def test_subset_covers_all_glyphs(self):
        text = json.dumps(CONTENT, ensure_ascii=False)
        chars = {c for c in text if not c.isspace()}
        fr_inter = cmaps(font_css(text))
        self.assertTrue(chars <= set().union(*fr_inter))
        inter = set().union(*(c for c in fr_inter[1:]))
        inter_strs = [CONTENT["pills"][i]["label"] for i in range(len(CONTENT["pills"]))]
        for k in CONTENT["kpis"]:
            inter_strs += [k["source"], k["label"], k["desc"]]
        for s in inter_strs:
            self.assertTrue({c for c in s if not c.isspace()} <= inter, s)

    def test_wrap_fits(self):
        for k in CONTENT["kpis"]:
            lines = wrap(k["desc"], DESC_WRAP)
            self.assertTrue(all(len(l) <= DESC_WRAP for l in lines))
            self.assertEqual(" ".join(lines), k["desc"])
            svg = kpi_svg(k["source"], k["value"], k["label"], k["desc"], k["residency"])
            for l in lines:
                self.assertIn(l, svg)

    def test_no_authorship_percent(self):
        s = json.dumps(CONTENT, ensure_ascii=False)
        self.assertNotIn("dos commits", s)
        self.assertNotIn("%", s)


class HeroTests(unittest.TestCase):
    def test_hero_webp(self):
        from PIL import Image, ImageChops, ImageStat
        p = ROOT / "assets" / "a" / "hero.webp"
        self.assertTrue(p.exists())
        self.assertLessEqual(p.stat().st_size, 5 * 1024 * 1024)
        with Image.open(p) as im:
            self.assertTrue(im.is_animated)
            self.assertGreaterEqual(im.n_frames, 60)
            self.assertEqual(im.size, (1760, 560))
            self.assertEqual(im.info.get("loop"), 0)
            im.seek(1)
            im.load()  # Pillow fills a WebP frame's duration on load
            self.assertAlmostEqual(im.info["duration"], 1000 / 15, delta=2)
            gray = lambda: im.convert("L").resize((220, 70))
            im.seek(0)
            first = gray()
            im.seek(im.n_frames - 1)
            last = gray()
        self.assertLess(ImageStat.Stat(ImageChops.difference(first, last)).mean[0], 6.0)


class ReadmeTests(unittest.TestCase):
    def _readme(self):
        return (ROOT / "README.md").read_bytes()

    def test_readme_is_variant_a(self):
        self.assertEqual(self._readme(), (ROOT / "variants" / "a.md").read_bytes())

    def test_readme_assets_exist(self):
        srcs = re.findall(r'src="(assets/[^"]+)"', self._readme().decode("utf-8"))
        self.assertGreaterEqual(len(srcs), 20)
        for s in srcs:
            self.assertTrue((ROOT / s).exists(), s)

    def test_readme_no_authorship_percent(self):
        t = self._readme().decode("utf-8")
        self.assertNotIn("dos commits", t)
        self.assertNotIn("Product Owner", t)
        self.assertEqual(re.findall(r"\d\s*%", re.sub(r'width="\d+%"', "", t)), [])

    def test_snake_outputs_ember(self):
        y = (ROOT / ".github" / "workflows" / "snake.yml").read_text(encoding="utf-8")
        self.assertIn("#ffb066", y)
        self.assertIn("#e5484d", y)


if __name__ == "__main__":
    unittest.main()
