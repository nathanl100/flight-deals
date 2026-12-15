"""Award availability from seats.aero's Partner API (Pro subscription).

Docs: https://developers.seats.aero  — the cached-search endpoint returns one row
per route/date/program with availability and mileage cost for each cabin.
"""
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

    def __init__(self, key, cache_hours=20):
        self.key = key
        self.cache_hours = cache_hours
        self.calls = 0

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

        fares = []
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
        return fares
