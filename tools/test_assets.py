import base64, io, json, re, tempfile, unittest
from pathlib import Path
from fontTools.ttLib import TTFont
from tools.build_assets import CONTENT, DESC_WRAP, build, font_css, kpi_svg, wrap

WANT = {"pill-portfolio", "pill-cv", "pill-linkedin", "pill-email",
        "kpi-carristas-tasks", "kpi-confereai", "kpi-carristas-api"}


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

    def test_svgs_are_self_contained(self):
        for p in self.paths:
            s = p.read_text(encoding="utf-8")
            self.assertNotIn("<script", s)
            self.assertEqual(re.findall(r"http\S*", s.replace("http://www.w3.org/2000/svg", "")), [], p.name)
            self.assertIn("data:font/woff;base64,", s)

    def test_card_has_own_background(self):
        for p in self.paths:
            if p.stem.startswith("kpi-"):
                self.assertIn('fill="#14110e"', p.read_text(encoding="utf-8").split("<rect", 2)[1])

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


if __name__ == "__main__":
    unittest.main()
