"""Runs the whole pipeline on sample data: python -m unittest discover tests"""
import json
import re
import tempfile
import unittest
from pathlib import Path

from flightdeals import __main__ as cli, data, scoring
from flightdeals.models import Fare


class Smoke(unittest.TestCase):
    def test_full_run(self):
        out = Path(tempfile.mkdtemp()) / "d.html"
        self.assertEqual(cli.main(["--sample", "--out", str(out)]), 0)
        payload = json.loads(re.search(r"const D = (\{.*?\});\n", out.read_text(), re.S).group(1))
        legs = {f["leg"] for f in payload["fares"]}
        self.assertTrue({"to_mexico", "to_central", "into_south", "to_peru", "home", "explore"} <= legs)
        hotels = payload["hotels"]["items"]
        self.assertTrue(any(h["local"] for h in hotels))
        self.assertFalse(any(h["local"] for h in hotels if h["stay"] == "lima_airport"
                             and re.search("Marriott|Hilton|Holiday", h["name"])))
        # The Cusco leg keeps LATAM only (sample airlines are random, so it may be empty).
        self.assertTrue(all("LATAM" in f["airlines"] for f in payload["fares"] if f["leg"] == "cusco"))

    def test_points_pooling(self):
        bal = {"amex": 120000, "chase": 60000, "alaska": 40000}
        self.assertEqual(data.points_available("aeroplan", bal), 180000)
        self.assertEqual(data.points_available("lifemiles", bal), 120000)
        self.assertEqual(data.points_available("alaska", bal), 40000)

    def test_award_scoring(self):
        cfg = {"points": {"amex": 120000, "chase": 60000}, "traveler": {"positioning": {"PDX": 0}},
               "scoring": {"region_weights": {"taiwan": 1.0}}}
        ok = Fare("x", "award", "PDX", "TPE", "2027-03-10", "business", points=87500, program="aeroplan", price_usd=60)
        broke = Fare("x", "award", "PDX", "TPE", "2027-03-10", "business", points=250000, program="aeroplan", price_usd=60)
        scoring.score_all([ok, broke], cfg)
        self.assertTrue(ok.affordable and not broke.affordable)
        self.assertGreater(ok.score, broke.score)
        self.assertGreater(ok.cpp, 3)


if __name__ == "__main__":
    unittest.main()
