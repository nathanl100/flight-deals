from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class Fare:
    leg: str                  # leg id, or "explore"
    kind: str                 # "cash" or "award"
    origin: str
    destination: str
    depart: str               # YYYY-MM-DD
    cabin: str                # economy / premium / business
    trip: str = "oneway"      # oneway / roundtrip
    return_date: Optional[str] = None
    price_usd: Optional[float] = None    # cash fare, or award taxes for awards
    points: Optional[int] = None
    program: Optional[str] = None        # seats.aero source key
    airlines: str = ""
    stops: Optional[int] = None
    duration_min: Optional[int] = None
    seats: Optional[int] = None
    typical_low: Optional[float] = None  # Google's typical range when known
    typical_high: Optional[float] = None
    source: str = "sample"               # sample / serpapi / seats.aero
    link: str = ""
    group: str = ""                      # explore destination code (e.g. TYO); multi-city: entry city
    route: str = ""                      # multi-city: "PDX→MGA · MGA→BOG · LIM→PDX"
    seat: str = ""                       # business/first: flat / recliner+ / recliner / basic (see seats.py)
    seat_detail: str = ""                # per flight, e.g. "AM646 Boeing 787: lie-flat"
    seat_score: Optional[float] = None   # comfort weighted by time on each flight
    # filled in by scoring
    score: float = 0.0
    value_index: float = 0.0
    cpp: Optional[float] = None
    affordable: Optional[bool] = None
    season: str = "O"
    season_note: str = ""
    effective_usd: Optional[float] = None
    reasons: list = field(default_factory=list)

    def key(self):
        return "|".join(str(x) for x in (self.leg, self.kind, self.origin, self.destination,
                                         self.depart, self.return_date, self.cabin, self.program))

    def to_dict(self):
        return asdict(self)


def google_flights_link(origin, destination, depart, cabin, return_date=None):
    import urllib.parse
    q = f"Flights from {origin} to {destination} on {depart}"
    q += f" returning {return_date}" if return_date else " one way"
    if cabin != "economy":
        q += f" {cabin} class"
    return "https://www.google.com/travel/flights?q=" + urllib.parse.quote(q)


def google_flights_multi_link(legs, cabin):
    import urllib.parse
    q = "Flights " + ", then ".join(f"from {o} to {d} on {t}" for o, d, t in legs)
    if cabin != "economy":
        q += f" {cabin} class"
    return "https://www.google.com/travel/flights?q=" + urllib.parse.quote(q)


def seats_aero_link(origin, destination, depart):
    import urllib.parse
    return "https://seats.aero/search?" + urllib.parse.urlencode(
        {"origins": origin, "destinations": destination, "date": depart})
