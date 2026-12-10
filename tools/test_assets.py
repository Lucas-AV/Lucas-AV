import base64, io, json, re, tempfile, unittest
from pathlib import Path
from fontTools.ttLib import TTFont
from tools.build_assets import CONTENT, DARK, DESC_WRAP, LIGHT, ROOT, build, cta_svg, font_css, kpi_svg, wrap

WANT = {"pill-portfolio", "pill-cv", "pill-linkedin", "pill-email",
        "kpi-carristas-tasks", "kpi-confereai", "kpi-carristas-api"}
WANT_A2 = {"timeline", "stack", "cta", "about", "heading-projetos", "heading-trajetoria", "heading-stack"}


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
        for stem, pal in (("pill-portfolio", DARK), ("pill-portfolio-light", LIGHT)):
            svg = next(p for p in self.paths if p.stem == stem).read_text(encoding="utf-8")
            self.assertIn(f'fill="{pal["pill_fill"]}"', svg.split("<rect", 2)[1])
            self.assertEqual(svg.count("data:font/woff"), 1)

    def test_build_writes_all_a_assets(self):
        self.assertTrue(WANT_A2 <= {p.stem for p in self.paths})

    def test_project_copy_fits(self):
        for k in CONTENT["projects"]:
            self.assertLessEqual(len(k["desc"]), 110, k["key"])
            self.assertLessEqual(len(wrap(k["desc"], 52 if k["large"] else 34)), 3, k["key"])

    def test_animated_project_cards_exist_and_are_used(self):
        readme = (ROOT / "variants" / "a.md").read_text(encoding="utf-8")
        for k in CONTENT["projects"]:
            for name in (f'{k["file"]}.svg', f'{k["file"]}-light.svg'):
                svg = (ROOT / "assets" / "a" / name).read_text(encoding="utf-8")
                self.assertIn("@media (prefers-reduced-motion:no-preference)", svg, name)
                self.assertIn(f"assets/a/{name}", readme)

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

    def _first_rect(self, p):
        return p.read_text(encoding="utf-8").split("<rect", 2)[1]

    def test_card_has_own_background(self):
        for p in self.paths:
            pal = LIGHT if p.stem.endswith("-light") else DARK
            base = p.stem.removesuffix("-light")
            if base.startswith(("kpi-", "project-")) or base in ("timeline", "stack", "about", "cta"):
                self.assertIn(f'fill="{pal["card"]}"', self._first_rect(p), p.name)
            elif base.startswith("heading-"):
                self.assertIn(f'fill="{pal["page"]}"', self._first_rect(p), p.name)

    def test_every_asset_has_light_variant(self):
        names = {p.name for p in self.paths}
        dark = {n for n in names if not n.endswith("-light.svg")}
        self.assertTrue(dark)
        for n in dark:
            self.assertIn(n.replace(".svg", "-light.svg"), names)

    def test_light_variants_use_light_palette(self):
        for p in self.paths:
            if p.stem.endswith("-light"):
                s = p.read_text(encoding="utf-8")
                self.assertTrue("#f6f8fa" in s or "#ffffff" in s, p.name)
                for bad in ("#161b22", "#e6edf3", "#ffcf94"):
                    self.assertNotIn(bad, s, p.name)

    def test_dark_variants_use_github_dark(self):
        self.assertEqual((DARK["card"], DARK["page"]), ("#161b22", "#0d1117"))
        for p in self.paths:
            if p.stem in ("kpi-confereai", "timeline", "about"):
                self.assertIn('fill="#161b22"', self._first_rect(p))
            elif p.stem.startswith("heading-") and not p.stem.endswith("-light"):
                self.assertIn('fill="#0d1117"', self._first_rect(p))

    def test_about_card_copy(self):
        copy = CONTENT["about"]
        self.assertTrue(copy.startswith("Construo sistemas web") and copy.endswith("Inglês avançado (C1)."))
        for stem in ("about", "about-light"):
            svg = next(p for p in self.paths if p.stem == stem).read_text(encoding="utf-8")
            self.assertIn('text-anchor="middle"', svg)
            self.assertIn('width="840"', svg)
            texts = re.findall(r"<text[^>]*>([^<]*)</text>", svg)
            self.assertGreaterEqual(len(texts), 2)
            self.assertEqual(" ".join(texts).replace("&amp;", "&"), copy)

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
            svg = kpi_svg(k["source"], k["value"], k["label"], k["desc"], k["residency"], DARK)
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

    def test_hero_background_is_github_dark(self):
        from PIL import Image
        with Image.open(ROOT / "assets" / "a" / "hero.webp") as im:
            im.seek(0)
            rgb = im.convert("RGB")
        for xy in ((4, 4), (1755, 555)):
            for got, want in zip(rgb.getpixel(xy), (13, 17, 23)):
                self.assertLessEqual(abs(got - want), 4, xy)


class ReadmeTests(unittest.TestCase):
    def _readme(self):
        return (ROOT / "README.md").read_bytes()

    def test_readme_is_variant_a(self):
        self.assertEqual(self._readme(), (ROOT / "variants" / "a.md").read_bytes())

    def test_readme_assets_exist(self):
        srcs = re.findall(r'src="(assets/[^"]+)"', self._readme().decode("utf-8"))
        self.assertGreaterEqual(len(srcs), 20)
        for s in srcs:
            if s == "assets/b/kpi-year.svg": continue  # written by the stats workflow (needs the token)
            self.assertTrue((ROOT / s).exists(), s)

    def test_readme_pictures_have_light_sources(self):
        t = self._readme().decode("utf-8").replace(chr(13) + chr(10), chr(10))
        for m in re.finditer(r'<img src="assets/a/([\w-]+)\.svg"', t):
            name = m.group(1)
            want = f'<picture>\n<source media="(prefers-color-scheme: light)" srcset="assets/a/{name}-light.svg">\n{m.group(0)}'
            self.assertIn(want, t, name)
            self.assertTrue((ROOT / "assets" / "a" / f"{name}-light.svg").exists(), name)

    def test_readme_has_blackhole_picture(self):
        t = self._readme().decode("utf-8").replace(chr(13) + chr(10), chr(10))
        self.assertIn('<picture>\n<source media="(prefers-color-scheme: light)" srcset="assets/a/blackhole-light.svg">\n<img src="assets/a/blackhole.svg"', t)
        for n in ("blackhole.svg", "blackhole-light.svg"):
            self.assertTrue((ROOT / "assets" / "a" / n).exists(), n)
        self.assertNotIn("github-contribution-grid-snake", t)

    def test_readme_has_about_card_not_paragraph(self):
        t = self._readme().decode("utf-8")
        self.assertIn("assets/a/about.svg", t)
        self.assertNotIn("Construo sistemas web</p>", t)
        self.assertEqual(t.count("Construo sistemas web"), 1)  # only the about card's alt

    def test_readme_no_authorship_percent(self):
        t = self._readme().decode("utf-8")
        self.assertNotIn("dos commits", t)
        self.assertNotIn("Product Owner", t)
        self.assertEqual(re.findall(r"\d\s*%", re.sub(r'width="\d+%"', "", t)), [])

    def test_snake_outputs_ember(self):
        y = (ROOT / ".github" / "workflows" / "snake.yml").read_text(encoding="utf-8")
        self.assertIn("#ffb066", y)
        self.assertIn("#bc4c00", y)
        self.assertNotIn("#e5484d", y)
        self.assertIn("github-contribution-grid-snake-green.svg", y)
        self.assertIn("github-contribution-grid-snake-green-dark.svg", y)

    def test_cta_glow_from_palette_key_not_identity(self):
        self.assertIn('stop-opacity=".28"', cta_svg(dict(DARK)))
        self.assertIn('stop-opacity=".14"', cta_svg(dict(LIGHT)))


if __name__ == "__main__":
    unittest.main()
