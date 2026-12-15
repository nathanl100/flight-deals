"""Award availability from seats.aero's Partner API (Pro subscription).

Docs: https://developers.seats.aero  — the cached-search endpoint returns one row
per route/date/program with availability and mileage cost for each cabin.
"""
from .. import seats as seatinfo
from ..models import Fare, seats_aero_link
from .http import get_json

URL = "https://seats.aero/partnerapi/search"
CABIN_LETTER = {"economy": "Y", "premium": "W", "business": "J", "first": "F"}


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


# Rough exchange rates for taxes charged in other currencies (good enough to
# compare options; the booking site shows the exact amount).
USD_PER = {"USD": 1.0, "CAD": 0.72, "MXN": 0.055, "EUR": 1.08, "GBP": 1.27, "COP": 0.00025, "PEN": 0.27, "BRL": 0.18}


class SeatsAeroAward:
    name = "seats.aero"
    live = True

    def __init__(self, key, cache_hours=20, max_trip_lookups=40):
        self.key = key
        self.cache_hours = cache_hours
        self.calls = 0
        self.trip_calls = 0                  # itinerary lookups (for aircraft / seat type)
        self.max_trip_lookups = max_trip_lookups

    def search(self, leg, origins, destinations, start, end, cabins, max_pages=5):
        rows, cursor, skip = [], None, 0
        for _ in range(max_pages):
            params = {
                "origin_airport": ",".join(origins),
                "destination_airport": ",".join(destinations),
                "start_date": start, "end_date": end, "take": 1000,
                # Only rows with seats in the cabins we want: far fewer pages.
                "cabins": ",".join(cabins),
            }
            if cursor:
                params.update(cursor=cursor, skip=skip)
            data, cached = get_json(URL, params, headers={"Partner-Authorization": self.key},
                                    cache_hours=self.cache_hours)
            if not cached:
                self.calls += 1
            batch = data.get("data") or []
            rows.extend(batch)
            if not data.get("hasMore") or not batch:
                break
        else:
            self.truncated = getattr(self, "truncated", 0) + 1
            cursor = data.get("cursor")
            skip += len(batch)

        fares, pairs = [], []
        for r in rows:
            route = r.get("Route") or {}
            o = route.get("OriginAirport") or r.get("OriginAirport")
            d = route.get("DestinationAirport") or r.get("DestinationAirport")
            date = (r.get("Date") or r.get("ParsedDate") or "")[:10]
            program = r.get("Source") or route.get("Source")
            for cabin in cabins:
                L = CABIN_LETTER[cabin]
                if not r.get(f"{L}Available"):
                    continue
                pts = _int(r.get(f"{L}MileageCost"))
                if not pts:
                    continue
                taxes = _int(r.get(f"{L}TotalTaxes"))
                # Taxes are reported in the currency's minor unit (cents).
                rate = USD_PER.get(r.get("TaxesCurrency") or "USD")
                taxes_usd = round(taxes / 100 * rate, 2) if taxes is not None and rate else None
                fares.append(Fare(
                    leg=leg, kind="award", origin=o, destination=d, depart=date, cabin=cabin,
                    points=pts, program=program, price_usd=taxes_usd,
                    airlines=r.get(f"{L}Airlines") or "",
                    stops=0 if r.get(f"{L}Direct") else None,
                    seats=_int(r.get(f"{L}RemainingSeats")),
                    source=self.name, link=seats_aero_link(o, d, date),
                ))
                pairs.append((r, fares[-1]))
        if leg != "explore":
            self._add_seats(pairs)
        return fares

    def _add_seats(self, pairs):
        """Look up the itineraries behind business/first rows (cheapest first, within
        the lookup budget) to get flights and aircraft, then pick the itinerary with
        the best seat at that price."""
        todo = sorted((p for p in pairs if p[1].cabin in ("business", "first")), key=lambda p: p[1].points)
        cache = {}
        for r, f in todo:
            rid = r.get("ID")
            if not rid:
                continue
            if rid not in cache:
                if self.trip_calls >= self.max_trip_lookups:
                    continue
                try:
                    data, cached = get_json(f"https://seats.aero/partnerapi/trips/{rid}", {},
                                            headers={"Partner-Authorization": self.key},
                                            cache_hours=self.cache_hours)
                except Exception:
                    continue
                if not cached:
                    self.trip_calls += 1
                cache[rid] = data.get("data") or []
            best = None
            for t in cache[rid]:
                if (t.get("Cabin") or "").lower() != f.cabin:
                    continue
                segs = sorted(t.get("AvailabilitySegments") or [], key=lambda x: x.get("Order", 0))
                seat, detail, comfort = seatinfo.summarize(
                    [(x.get("FlightNumber"), x.get("AircraftName"), x.get("Duration")) for x in segs])
                k = (_int(t.get("MileageCost")) or 10**9) > f.points, -(comfort or 0), \
                    _int(t.get("MileageCost")) or 0, t.get("TotalDuration") or 0
                if best is None or k < best[0]:
                    best = (k, seat, detail, segs, t, comfort)
            if best:
                _, f.seat, f.seat_detail, segs, t, f.seat_score = best
                f.stops = max(0, len(segs) - 1)
                f.duration_min = t.get("TotalDuration") or f.duration_min
