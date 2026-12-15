"""Live mode against a fake SerpApi: pacing, resuming, and a missing seats.aero key."""
import io
import json
import os
import re
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from flightdeals import __main__ as cli
from flightdeals.providers import http


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_serpapi(per_hour, calls):
    def urlopen(req, timeout=None, context=None):
        url = req.full_url
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
        if "account.json" in url:
            body = {"account_rate_limit_per_hour": per_hour, "this_hour_searches": 0, "total_searches_left": 1000}
        else:
            calls.append(q)
            if q["engine"] == "google_hotels":
                body = {"properties": [{"name": "Hyatt Regency Test", "rate_per_night": {"extracted_lowest": 150},
                                        "total_rate": {"extracted_lowest": 600}, "overall_rating": 4.5,
                                        "extracted_hotel_class": 5}]}
            else:
                if "multi_city_json" in q:
                    first = json.loads(q["multi_city_json"])[0]
                    q = {**q, "departure_id": first["departure_id"], "arrival_id": first["arrival_id"]}
                o, d = q["departure_id"].split(",")[0], q["arrival_id"].split(",")[0]
                body = {"best_flights": [{"price": 500, "total_duration": 700, "layovers": [],
                                          "flights": [{"airline": "Test Air", "departure_airport": {"id": o},
                                                       "arrival_airport": {"id": d}}]}],
                        "price_insights": {"typical_price_range": [600, 800]}}
        return FakeResp(json.dumps(body).encode())
    return urlopen


class Limits(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.env = mock.patch.dict(os.environ, {"SERPAPI_API_KEY": "test"}, clear=False)
        self.env.start()
        os.environ.pop("SEATS_AERO_API_KEY", None)
        self.cache = mock.patch.object(http, "CACHE_DIR", self.tmp)
        self.cache.start()

    def tearDown(self):
        self.env.stop()
        self.cache.stop()

    def run_cli(self, calls, *extra):
        out = self.tmp / "d.html"
        with mock.patch.object(http.urllib.request, "urlopen", fake_serpapi(5, calls)), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as so:
            cli.main(["--no-explore", "--out", str(out), *extra])
        payload = json.loads(re.search(r"const D = (\{.*?\});\n", out.read_text(), re.S).group(1))
        return payload, so.getvalue()

    def test_pauses_at_hourly_limit_and_resumes(self):
        calls = []
        d, text = self.run_cli(calls)
        self.assertEqual(len(calls), 5)                        # stopped at the plan's limit
        self.assertGreater(d["meta"]["paused"], 0)
        self.assertIn("Paused", text)
        self.assertIn("seats.aero", d["meta"]["off"])          # missing key: switched off...
        self.assertFalse(any(f.get("source") == "sample" for f in d["fares"]))   # ...not faked
        self.assertFalse(any(f["kind"] == "award" for f in d["fares"]))

        # Still inside the hour: nothing new is paid for.
        calls2 = []
        self.run_cli(calls2)
        self.assertEqual(len(calls2), 0)

        # An hour later: picks up where it left off, without repeating finished searches.
        rate = self.tmp / "rate_SerpApi.json"
        rate.write_text(json.dumps([t - 3700 for t in json.loads(rate.read_text())]))
        calls3 = []
        self.run_cli(calls3)
        self.assertEqual(len(calls3), 5)
        first = {json.dumps(c, sort_keys=True) for c in calls}
        self.assertFalse(first & {json.dumps(c, sort_keys=True) for c in calls3})


if __name__ == "__main__":
    unittest.main()
