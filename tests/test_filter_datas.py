import unittest
from datetime import datetime

from TwitchChannelPointsMiner.classes.AnalyticsServer import filter_datas


def ms(day, hour=12):
    return int(datetime(2026, 1, day, hour).timestamp() * 1000)


class FilterDatasTest(unittest.TestCase):
    def data(self):
        return {
            "series": [
                {"x": ms(3), "y": 30, "z": "Watch"},
                {"x": ms(1), "y": 10, "z": "Watch"},
                {"x": ms(2), "y": 25, "z": "Claim"},
                {"x": ms(2), "y": 20, "z": "Watch"},
            ],
            "annotations": [
                {"x": ms(3), "label": "b"},
                {"x": ms(1), "label": "a"},
            ],
        }

    def test_filters_by_day_and_sorts(self):
        out = filter_datas("2026-01-02", "2026-01-03", self.data())
        self.assertEqual([p["y"] for p in out["series"]], [20, 25, 30])
        self.assertEqual([a["label"] for a in out["annotations"]], ["b"])

    def test_range_without_data_draws_last_known_balance(self):
        out = filter_datas("2026-01-05", "2026-01-06", self.data())
        self.assertEqual([p["y"] for p in out["series"]], [30, 30])
        self.assertEqual({p["z"] for p in out["series"]}, {"No Stream"})
        self.assertEqual(out["annotations"], [])

    def test_file_without_annotations(self):
        data = self.data()
        del data["annotations"]
        self.assertEqual(filter_datas(None, None, data)["annotations"], [])

    def test_range_before_first_entry_is_empty_not_a_crash(self):
        data = self.data()
        data["series"] = data["series"][:1]
        out = filter_datas("2025-01-01", "2025-01-02", data)
        self.assertEqual(out["series"], [])
