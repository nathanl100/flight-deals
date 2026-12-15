"""Cash fares from Google Flights via SerpApi (https://serpapi.com/google-flights-api)."""
import json

from .. import seats as seatinfo
from ..models import Fare, google_flights_link, google_flights_multi_link
from .http import get_json

URL = "https://serpapi.com/search.json"
TRAVEL_CLASS = {"economy": 1, "premium": 2, "business": 3, "first": 4}


class SerpApiCash:
    name = "serpapi"
    live = True

    def __init__(self, key, cache_hours=20, limiter=None):
        self.key = key
        self.cache_hours = cache_hours
        self.limiter = limiter
        self.calls = 0       # paid calls this run (cache hits are free)

    def search(self, leg, origins, destinations, depart, cabin, trip="oneway", return_date=None):
        params = {
            "engine": "google_flights",
            "departure_id": ",".join(origins),
            "arrival_id": ",".join(destinations),
            "outbound_date": depart,
            "type": 1 if trip == "roundtrip" else 2,
            "travel_class": TRAVEL_CLASS[cabin],
            "currency": "USD", "hl": "en", "gl": "us",
            "api_key": self.key,
        }
        if trip == "roundtrip":
            params["return_date"] = return_date
        data, cached = get_json(URL, params, cache_hours=self.cache_hours, limiter=self.limiter)
        if not cached:
            self.calls += 1
        if data.get("error"):
            # "no results" is a normal answer; anything else is a real problem
            if "hasn't returned any results" in data["error"]:
                return []
            raise RuntimeError(f"SerpApi: {data['error']}")

        insights = data.get("price_insights") or {}
        low, high = (insights.get("typical_price_range") or [None, None])[:2]
        fares = []
        for item in (data.get("best_flights") or []) + (data.get("other_flights") or []):
            segs = item.get("flights") or []
            if not segs or not item.get("price"):
                continue
            o = segs[0]["departure_airport"]["id"]
            d = segs[-1]["arrival_airport"]["id"]
            airlines = []
            for s in segs:
                if s.get("airline") and s["airline"] not in airlines:
                    airlines.append(s["airline"])
            seat, detail, comfort = _seats(segs, cabin)
            fares.append(Fare(
                leg=leg, kind="cash", origin=o, destination=d, depart=depart,
                cabin=cabin, trip=trip, return_date=return_date,
                price_usd=float(item["price"]), airlines=", ".join(airlines),
                stops=len(item.get("layovers") or []), duration_min=item.get("total_duration"),
                typical_low=low, typical_high=high, source=self.name,
                link=google_flights_link(o, d, depart, cabin, return_date),
                seat=seat, seat_detail=detail, seat_score=comfort,
            ))
        return fares

    def search_multi(self, leg, legs, cabin, group=""):
        """One multi-city ticket. Google's price on the first-flight options is the
        lowest total for the whole itinerary."""
        params = {"engine": "google_flights", "type": 3, "travel_class": TRAVEL_CLASS[cabin],
                  "multi_city_json": json.dumps([{"departure_id": o, "arrival_id": d, "date": t} for o, d, t in legs]),
                  "currency": "USD", "hl": "en", "gl": "us", "api_key": self.key}
        data, cached = get_json(URL, params, cache_hours=self.cache_hours, limiter=self.limiter)
        if not cached:
            self.calls += 1
        if data.get("error"):
            if "hasn't returned any results" in data["error"]:
                return []
            raise RuntimeError(f"SerpApi: {data['error']}")
        opts = [o for o in (data.get("best_flights") or []) + (data.get("other_flights") or []) if o.get("price")]
        if not opts:
            return []
        best = min(opts, key=lambda o: o["price"])
        airlines = []
        for s in best.get("flights") or []:
            if s.get("airline") and s["airline"] not in airlines:
                airlines.append(s["airline"])
        insights = data.get("price_insights") or {}
        low, high = (insights.get("typical_price_range") or [None, None])[:2]
        return [Fare(leg=leg, kind="cash", origin=legs[0][0], destination=legs[0][1], depart=legs[0][2],
                     return_date=legs[-1][2], cabin=cabin, trip="multicity", price_usd=float(best["price"]),
                     airlines=", ".join(airlines), stops=len(best.get("layovers") or []),
                     duration_min=best.get("total_duration"), typical_low=low, typical_high=high,
                     source=self.name, group=group, route=" · ".join(f"{o}→{d}" for o, d, _ in legs),
                     link=google_flights_multi_link(legs, cabin))]


def _seats(segs, cabin):
    """Seat type for a business/first itinerary from Google's per-flight labels,
    and remember each flight's label for matching points itineraries."""
    if cabin not in ("business", "first"):
        return "", "", None
    out = []
    for s in segs:
        fn = seatinfo.norm_flight(s.get("flight_number"))
        st = seatinfo.from_google(s.get("extensions"))
        if fn and st:
            seatinfo.KNOWN[fn] = st
        out.append((fn, s.get("airplane", ""), s.get("duration") or 0))
    return seatinfo.summarize(out)
