import copy, json, unittest, urllib.request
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

    def test_languages_top6_pct(self):
        self.assertEqual(self.d["languages"], [
            {"name": "Python", "pct": 60.0}, {"name": "TypeScript", "pct": 30.0},
            {"name": "PHP", "pct": 5.0}, {"name": "Vue", "pct": 2.0},
            {"name": "CSS", "pct": 1.0}, {"name": "HTML", "pct": 0.8}])

    def test_project_fallback_none(self):
        raw = copy.deepcopy(RAW)
        raw["repos"] = {"Lucas-AV/ConfereAI": None}
        d = bs.derive(raw, TODAY)
        self.assertIsNone(d["projects"]["confereai"])
        self.assertIsNone(d["projects"]["carristas"])

    def test_carristas_sums_repos(self):
        # latest push 2026-11-30T02:00Z = 29/11 in Sao Paulo
        self.assertEqual(self.d["projects"]["carristas"], {"commits": 65, "last": "29/11", "language": "PHP"})
        self.assertEqual(self.d["projects"]["ticketz"], {"commits": 12, "last": "20/11", "language": "Java"})
        self.assertIsNone(self.d["projects"]["confereai"])


class FetchTests(unittest.TestCase):
    def test_fetch_builds_query_without_network(self):
        def day(d, c): return {"date": d, "contributionCount": c}

        def main(has_next, cursor, size):
            return {"data": {"viewer": {"id": "U1",
                "contributionsCollection": {"contributionCalendar": {"weeks": [
                    {"contributionDays": [day("2026-12-01", 2), day("2026-12-02", 0)]}]}},
                "repositories": {"pageInfo": {"hasNextPage": has_next, "endCursor": cursor},
                    "nodes": [{"languages": {"edges": [{"size": size, "node": {"name": "Python"}}]}}]}}}}

        def fake(req, timeout=None):
            body = json.loads(req.data)
            self.assertEqual(req.get_header("Authorization"), "bearer tok")
            v = body["variables"]
            if "owner" in v:
                if v["name"] == "ticketz":
                    self.assertEqual(v["id"], "U1")
                    self.assertEqual(v["since"], "2025-12-02T12:00:00Z")
                    return FakeResp({"data": {"repository": {"pushedAt": "2026-11-20T10:00:00Z",
                        "primaryLanguage": {"name": "Java"},
                        "defaultBranchRef": {"target": {"history": {"totalCount": 7}}}}}})
                return FakeResp({"data": {"repository": None}, "errors": [{"message": "not found"}]})
            return FakeResp(main(True, "c1", 10) if v["after"] is None else main(False, None, 5))

        now = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        with mock.patch.object(urllib.request, "urlopen", fake):
            raw = bs.fetch("tok", now)
        self.assertEqual(raw["calendar"], [{"date": "2026-12-01", "count": 2}, {"date": "2026-12-02", "count": 0}])
        self.assertEqual(raw["languages"], {"Python": 15})
        self.assertEqual(raw["repos"]["Lucas-AV/ticketz"],
                         {"commits": 7, "pushed_at": "2026-11-20T10:00:00Z", "language": "Java"})
        self.assertIsNone(raw["repos"]["Lucas-AV/ConfereAI"])
        self.assertEqual(len(raw["repos"]), 8)


if __name__ == "__main__":
    unittest.main()
