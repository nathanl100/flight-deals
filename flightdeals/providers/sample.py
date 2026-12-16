"""Made-up but realistic-looking fares so the whole pipeline runs without API keys.

Deterministic: the same route/date always gives the same number, so runs are
repeatable. Every fare it produces is tagged source="sample".
"""
import datetime as dt
import hashlib
import random

from .. import data
from ..models import Fare, google_flights_link, google_flights_multi_link, seats_aero_link

AIRLINES = {
    "japan": ["ANA", "JAL", "Delta", "United", "Zipair"],
    "taiwan": ["EVA Air", "China Airlines", "Starlux"],
    "seasia": ["EVA Air", "Cathay Pacific", "Singapore Airlines", "Korean Air", "Philippine Airlines"],
    "nicaragua": ["Avianca", "Copa", "United", "American"],
    "central_america": ["Alaska", "Avianca", "Copa", "United"],
    "mexico": ["Alaska", "Aeromexico", "Volaris"],
    "south_america": ["LATAM", "Avianca", "Copa", "Delta", "United"],
    "europe": ["Delta", "KLM", "Icelandair", "British Airways", "TAP Portugal"],
    "intra": ["VietJet", "AirAsia", "Scoot", "Cebu Pacific", "Peach", "Thai Airways", "EVA Air"],
}
HOURS = {"japan": 11, "taiwan": 13, "seasia": 17, "nicaragua": 9, "central_america": 8,
         "mexico": 6, "south_america": 13, "europe": 13, "intra": 4}

# One-way award cost from the West Coast: program -> (economy, business)
AWARD_CHART = {
    "japan": {"aeroplan": (35000, 75000), "alaska": (30000, 60000), "united": (40000, 88000),
              "lifemiles": (39000, 78000), "delta": (45000, 115000)},
    "taiwan": {"aeroplan": (40000, 87500), "alaska": (37500, 80000), "united": (40000, 88000),
               "lifemiles": (39000, 78000)},
    "seasia": {"aeroplan": (45000, 87500), "singapore": (52000, 105000), "alaska": (40000, 80000),
               "united": (45000, 88000), "cathay": (40000, 90000)},
    "nicaragua": {"lifemiles": (17500, 35000), "aeroplan": (22500, 45000), "alaska": (20000, 45000),
                  "united": (25000, 55000)},
    "central_america": {"lifemiles": (17500, 35000), "aeroplan": (22500, 45000),
                        "alaska": (17500, 40000), "united": (25000, 55000)},
    "mexico": {"alaska": (12500, 30000), "aeroplan": (17500, 35000), "lifemiles": (15000, 30000),
               "flyingblue": (15000, 35000), "delta": (16000, 45000)},
    "south_america": {"lifemiles": (25000, 63000), "aeroplan": (30000, 60000), "alaska": (25000, 55000),
                      "united": (30000, 70000), "flyingblue": (25000, 60000)},
    "europe": {"flyingblue": (25000, 60000), "aeroplan": (35000, 70000),
               "virginatlantic": (20000, 50000), "united": (40000, 88000)},
}


def _rng(*parts):
    h = hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(h[:12], 16))


def _far_region(o, d):
    ro, rd = data.region(o), data.region(d)
    if ro != "home" and rd != "home":
        return "intra"
    return rd if rd != "home" else ro


def _season_mult(code, date):
    m = dt.date.fromisoformat(date).month
    s, _ = data.season(code, m)
    mult = {"G": 1.12, "O": 1.0, "P": 0.85}[s]
    d = dt.date.fromisoformat(date)
    if data.country(code) == "japan" and (d.month, d.day) >= (3, 20) and (d.month, d.day) <= (4, 10):
        mult *= 1.25  # cherry blossom season
    if d.month in (6, 7, 8) and data.region(code) == "europe":
        mult *= 1.2
    return mult


class SampleCash:
    name = "sample"
    live = False

    def __init__(self):
        self.calls = 0

    def search(self, leg, origins, destinations, depart, cabin, trip="oneway", return_date=None):
        self.calls += 1
        fares = []
        for d in destinations:
            reg = _far_region(origins[0], d)
            if reg == "unknown":
                continue
            far_code = d if data.region(d) != "home" else origins[0]
            for o in origins:
                r = _rng("cash", o, d, depart, cabin, trip, return_date)
                if r.random() < 0.25 and len(origins) > 1:
                    continue  # not every origin has a good routing
                base = data.typical_price(o, d, cabin, trip)
                weekday = dt.date.fromisoformat(depart).weekday()
                mult = _season_mult(far_code, depart) * (0.92 if weekday in (1, 2) else 1.0)
                mult *= r.uniform(0.78, 1.25)
                if r.random() < 0.08:
                    mult *= 0.55  # a genuine deal / mistake-ish fare
                price = round(base * mult / 5) * 5
                stops = r.choices([0, 1, 2], [0.3, 0.55, 0.15])[0] if reg != "intra" else r.choice([0, 0, 1])
                if reg in ("seasia",) and stops == 0:
                    stops = 1
                hours = HOURS.get(reg, 2.5) + stops * r.uniform(2, 5)
                if trip == "roundtrip":
                    hours *= 1  # Google shows the outbound duration
                fares.append(Fare(
                    leg=leg, kind="cash", origin=o, destination=d, depart=depart, cabin=cabin,
                    trip=trip, return_date=return_date, price_usd=float(price),
                    airlines=", ".join(r.sample(AIRLINES[reg], k=min(len(AIRLINES[reg]), 1 + (stops > 0)))),
                    stops=stops, duration_min=int(hours * 60),
                    typical_low=round(base * 0.85), typical_high=round(base * 1.2),
                    source=self.name, link=google_flights_link(o, d, depart, cabin, return_date),
                ))
        return fares


def _sample_multi(self, leg, legs, cabin, group=""):
    self.calls += 1
    r = _rng("multi", repr(legs), cabin)
    base = sum(data.typical_price(o, d, cabin) for o, d, _ in legs) * 0.6
    price = round(base * r.uniform(0.75, 1.3) / 5) * 5
    return [Fare(leg=leg, kind="cash", origin=legs[0][0], destination=legs[0][1], depart=legs[0][2],
                 return_date=legs[-1][2], cabin=cabin, trip="multicity", price_usd=float(price),
                 airlines=r.choice(["Copa", "Avianca", "United", "Aeromexico"]), stops=1,
                 source="sample", group=group, route=" · ".join(f"{o}→{d}" for o, d, _ in legs),
                 link=google_flights_multi_link(legs, cabin))]


SampleCash.search_multi = _sample_multi


class SampleAward:
    name = "sample"
    live = False

    def __init__(self):
        self.calls = 0

    def search(self, leg, origins, destinations, start, end, cabins, max_pages=5):
        self.calls += 1
        fares = []
        day = dt.date.fromisoformat(start)
        last = dt.date.fromisoformat(end)
        while day <= last:
            ds = day.isoformat()
            for o in origins:
                for d in destinations:
                    reg = _far_region(o, d)
                    chart = AWARD_CHART.get(reg)
                    if not chart:
                        continue
                    for program, (y, j) in chart.items():
                        r = _rng("award", o, d, ds, program)
                        if r.random() < 0.55:
                            continue  # this program doesn't fly this route that day
                        for cabin in cabins:
                            pts = {"economy": y, "business": j, "premium": int(y * 1.6)}[cabin]
                            p_avail = {"economy": 0.45, "premium": 0.2, "business": 0.16}[cabin]
                            if o in ("PDX", "BOI") or d in ("PDX", "BOI"):
                                p_avail *= 0.6  # small airports have less saver space
                            if r.random() > p_avail:
                                continue
                            if r.random() < 0.3:
                                pts = int(pts * r.choice([1.25, 1.5, 2.0]))  # dynamic pricing
                            taxes = r.uniform(6, 90)
                            if program in ("virginatlantic", "flyingblue") and cabin == "business":
                                taxes += r.uniform(150, 400)
                            fares.append(Fare(
                                leg=leg, kind="award", origin=o, destination=d, depart=ds,
                                cabin=cabin, points=pts, program=program, price_usd=round(taxes, 2),
                                airlines=r.choice(AIRLINES[reg]), stops=r.choice([0, 0, 1, None]),
                                seats=r.choice([1, 2, 2, 4, 6]), source=self.name,
                                link=seats_aero_link(o, d, ds),
                            ))
            day += dt.timedelta(days=1)
        return fares
