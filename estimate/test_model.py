import unittest

from model import calculate


class EstimateTest(unittest.TestCase):
    def setUp(self):
        self.work = dict(name="Покраска", material="Краска", unit="л", surface="walls",
                         rate="0.25", waste=10, price=100, hours=.5, wage=200,
                         date="2025-01-01", source="Условный пример")
        self.room = dict(room="А", length=4, width="3", height=2.5, openings=3,
                         demo=True, works=[self.work])

    def test_multiple_surfaces(self):
        self.room["works"] += [dict(self.work, surface=s) for s in ("floor", "ceiling")]
        result = calculate(self.room)
        self.assertEqual((result["walls"], result["floor"]), (32, 12))
        self.assertEqual(result["rows"][0], dict(area=32, qty=8.8, cost=880,
                                                 time=16, labor=3200, total=4080))
        self.assertEqual(result["time"], 28)
        self.assertEqual(result["total"], 7140)

    def test_half_up_before_billing(self):
        self.room.update(length=1, width=1)
        self.work.update(surface="floor", rate=1.005, hours=.005, waste=0)
        self.assertEqual(calculate(self.room)["total"], 103)

    def test_bad_geometry_or_request(self):
        for change in (dict(length=0), dict(height=-1), dict(openings=35),
                       dict(works=[]), dict(room=" "), dict(demo="false"), dict(width=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                calculate({**self.room, **change})

    def test_bad_row(self):
        for change in (dict(rate="NaN"), dict(price=-1), dict(hours="Infinity"),
                       dict(date="2025-02-29"), dict(waste=101), dict(source=""),
                       dict(surface=[]), dict(wage="1e1000")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "№1"):
                calculate(dict(self.room, works=[{**self.work, **change}]))
