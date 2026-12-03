import os, re, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock
from xml.dom import minidom

from tools import build_blackhole as bh

COUNTS = [(i * 37) % 11 * 9 if i % 5 else 0 for i in range(371)]  # ~300 lit days


class T(unittest.TestCase):
    def test_levels_quartiles(self):
        self.assertEqual(bh.levels([0, 1, 2, 3, 4, 5, 6, 7, 8]), [0, 1, 1, 2, 2, 3, 3, 4, 4])
        self.assertEqual(bh.levels([0, 0]), [0, 0])

    def test_zero_days_never_fly(self):
        fl = bh.flights([0, 5, 0, 9, 0])
        self.assertEqual(len(fl), 2)
        self.assertTrue(all(f["level"] > 0 for f in fl))

    def test_loop_seam_identity(self):
        s = bh.svg(COUNTS, bh.DARK)
        kfs = re.findall(r"@keyframes k\d+\{(.*?)\}\}?(?=@)", s)
        self.assertEqual(len(kfs), len(bh.flights(COUNTS)))
        for k in re.findall(r"@keyframes k\d+\{.*?(?=@keyframes|@media)", s):
            self.assertTrue(k.split("{", 1)[1].startswith("0%,"))
            first = re.match(r"@keyframes k\d+\{0%,[\d.]+%\{([^}]*)\}", k).group(1)
            last = re.search(r"100%\{([^}]*)\}", k).group(1)
            self.assertEqual(first, bh.REST)
            self.assertEqual(last, bh.REST)
        self.assertIn("translate(0px,0px) rotate(0deg) scale(1);opacity:1", bh.REST)
        self.assertTrue(re.search(r"@keyframes hole\{0%\{[^}]*opacity:0\}", s))
        self.assertTrue(re.search(r"100%\{[^}]*opacity:0\}\}", s.split("@keyframes hole")[1].split("@keyframes k0")[0]))

    def test_svg_no_script_no_external_urls(self):
        s = bh.svg(COUNTS, bh.DARK)
        self.assertNotIn("<script", s)
        self.assertEqual(re.findall(r"https?://[^\"')\s]+", s), ["http://www.w3.org/2000/svg"])

    def test_reduced_motion_block_present(self):
        self.assertIn("@media (prefers-reduced-motion:reduce){.b,.h,.s{animation:none!important}}", bh.svg(COUNTS, bh.DARK))

    def test_svg_parses_as_xml(self):
        for p in (bh.DARK, bh.LIGHT):
            minidom.parseString(bh.svg(COUNTS, p))

    def test_flights_end_before_hole_fades(self):
        for f in bh.flights(COUNTS):
            self.assertLessEqual(f["launch"] + f["dur"], bh.BH_PASS + .5 + 1e-9)

    def test_light_uses_light_palette(self):
        s = bh.svg(COUNTS, bh.LIGHT)
        self.assertNotIn("#ffcf94", s)
        self.assertIn("#bc4c00", s)
        self.assertNotIn("#161b22", s)
        self.assertIn("#ffcf94", bh.svg(COUNTS, bh.DARK))

    def test_size_under_600kb(self):
        for p in (bh.DARK, bh.LIGHT):
            self.assertLess(len(bh.svg(COUNTS, p).encode()), 600_000)

    def test_calendar_starts_sunday(self):
        today = date(2026, 12, 2)
        cal = [{"date": (today - timedelta(days=i)).isoformat(), "count": 1} for i in range(400)][::-1]
        c = bh.calendar_counts(cal, today)
        self.assertLessEqual(len(c), 371)
        self.assertEqual((today - timedelta(days=len(c) - 1)).weekday(), 6)

    def test_main_does_not_write_on_fetch_error(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"GH_TOKEN": "x"}), \
                mock.patch.object(bh, "fetch", side_effect=RuntimeError("boom")):
            out = Path(d) / "o"
            with self.assertRaises(RuntimeError):
                bh.main(["--out", str(out)])
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
