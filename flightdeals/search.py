"""Turns config into searches, runs them within budget, and returns fares."""
import calendar
import datetime as dt
from collections import defaultdict

from . import data
from .models import Fare


def days(start, end, step=1):
    a, b = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    out, d = [], a
    while d <= b:
        out.append(d.isoformat())
        d += dt.timedelta(days=step)
    if out[-1] != b.isoformat() and step > 1:
        out.append(b.isoformat())
    return out


def shift(date, n):
    return (dt.date.fromisoformat(date) + dt.timedelta(days=n)).isoformat()


def group_by_country(codes):
    groups = defaultdict(list)
    for c in data.expand(codes):
        groups[data.country(c)].append(c)
    return list(groups.values())


def pair_roundtrips(outs, rets, min_stay, max_stay, leg, group_of=None):
    """Combine one-way awards into round trips on the same program."""
    by_key = defaultdict(list)
    for r in rets:
        by_key[(r.origin, r.program, r.cabin)].append(r)
    best = {}
    for o in outs:
        lo, hi = shift(o.depart, min_stay), shift(o.depart, max_stay)
        for r in by_key.get((o.destination, o.program, o.cabin), []):
            if not (lo <= r.depart <= hi) or data.region(r.destination) != "home":
                continue
            total = o.points + r.points
            k = (o.destination, o.program, o.cabin, o.depart[:7])
            if k not in best or total < best[k].points:
                taxes = (o.price_usd or 0) + (r.price_usd or 0)
                best[k] = Fare(
                    leg=leg, kind="award", origin=o.origin, destination=o.destination,
                    depart=o.depart, return_date=r.depart, cabin=o.cabin, trip="roundtrip",
                    points=total, program=o.program, price_usd=round(taxes, 2),
                    airlines=o.airlines if o.airlines == r.airlines else f"{o.airlines} / {r.airlines}",
                    stops=o.stops, seats=min(x for x in (o.seats or 9, r.seats or 9)),
                    source=o.source, link=o.link,
                    group=(group_of or {}).get(o.destination, ""),
                )
    return list(best.values())


class _Multi:
    """Adapter so multi-city searches share the budget/limit handling."""
    def __init__(self, cash):
        self.cash = cash

    @property
    def calls(self):
        return self.cash.calls

    def search(self, *args, **kw):
        return self.cash.search_multi(*args, **kw)


def fill(pattern, **subs):
    return [tuple(x.format(**subs) for x in leg) for leg in pattern]


class Runner:
    def __init__(self, cfg, cash, award, log=print):
        self.cfg, self.cash, self.award, self.log = cfg, cash, award, log
        b = cfg.get("budget", {})
        self.max_cash = b.get("max_cash_searches", 120)
        self.max_award = b.get("max_award_calls", 40)
        self.skipped = 0   # over this run's budget
        self.paused = 0    # over the plan's hourly/monthly limit
        self.errors = []

    # -- budget-aware wrappers ------------------------------------------------
    def _call(self, provider, limit, *args, **kw):
        from .providers.http import RateLimited
        if provider is None:          # that data source isn't connected
            return []
        if provider.calls >= limit:   # this run's own budget
            self.skipped += 1
            return []
        try:
            return provider.search(*args, **kw)
        except RateLimited:           # plan's hourly/monthly limit: resume on the next run
            self.paused += 1
            return []
        except Exception as e:        # keep going; report at the end
            self.errors.append(str(e))
            return []

    def _cash(self, *args, **kw):
        return self._call(self.cash, self.max_cash, *args, **kw)

    def _multi(self, *args, **kw):
        if self.cash is None:
            return []
        return self._call(_Multi(self.cash), self.max_cash, *args, **kw)

    def _award(self, *args, **kw):
        return self._call(self.award, self.max_award, *args, **kw)

    # -- trip legs --------------------------------------------------------------
    def run_leg(self, leg):
        lid, cabin, trip = leg["id"], leg.get("cabin", "economy"), leg.get("trip", "oneway")
        if trip == "multicity":
            fares = []
            for stop in leg["stops"]:
                for entry in leg.get("entries", [""]):
                    fares += self._multi(lid, fill(leg["pattern"], stop=stop, entry=entry), cabin, entry)
            return fares
        start, end = leg["dates"]
        kinds = leg.get("search", ["cash", "award"])
        stays = leg.get("stay_days", [7, 10])
        fares = []

        if "pairs" in leg:
            routes = [([p.split("-")[0]], [p.split("-")[1]]) for p in leg["pairs"]]
            step = leg.get("date_step", 6)
        else:
            routes = [(leg["origins"], g) for g in group_by_country(leg["destinations"])]
            step = leg.get("date_step", 3)

        if "cash" in kinds:
            for origins, dests in routes:
                for d in days(start, end, step):
                    if trip == "roundtrip" and "return_dates" in leg:   # fixed return window
                        for r in days(*leg["return_dates"]):
                            fares += self._cash(lid, origins, dests, d, cabin, "roundtrip", r)
                    elif trip == "roundtrip":
                        for stay in sorted(set([stays[0], stays[-1]])):
                            fares += self._cash(lid, origins, dests, d, cabin, "roundtrip", shift(d, stay))
                    else:
                        fares += self._cash(lid, origins, dests, d, cabin)

        if "award" in kinds and "pairs" in leg:
            for origins, dests in routes:
                fares += self._award(lid, origins, dests, start, end, [cabin])
        if "award" in kinds and "pairs" not in leg:
            origins, dests = leg["origins"], data.expand(leg["destinations"])
            outs = self._award(lid, origins, dests, start, end, [cabin])
            if trip == "roundtrip" and "return_dates" in leg:
                rs, re_ = leg["return_dates"]
                gap = lambda a, b: (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days
                rets = self._award(lid, dests, origins, rs, re_, [cabin])
                fares += pair_roundtrips(outs, rets, gap(end, rs), gap(start, re_), lid)
            elif trip == "roundtrip":
                rets = self._award(lid, dests, origins, shift(start, stays[0]), shift(end, stays[-1]), [cabin])
                fares += pair_roundtrips(outs, rets, stays[0], stays[-1], lid)
            else:
                fares += outs
        # Optional airline preference, e.g. airlines = ["LATAM"]: keep only cash
        # fares flown by one of them (points options are left alone).
        want = [a.lower() for a in leg.get("airlines", [])]
        if want:
            fares = [f for f in fares if f.kind != "cash" or any(a in (f.airlines or "").lower() for a in want)]
        return fares

    # -- flexible-date explorer ---------------------------------------------------
    def run_explore(self):
        ex = self.cfg.get("explore")
        if not ex:
            return []
        origins, stay = ex["origins"], ex.get("stay_days", 14)
        cabins = ex.get("cabins", ["economy"])
        group_of = {a: code for code in ex["destinations"] for a in data.expand([code])}
        fares = []

        # Awards first: two calls (out + back) cover every destination and month.
        months = ex["months"]
        first = f"{months[0]}-01"
        y, m = map(int, months[-1].split("-"))
        last = f"{months[-1]}-{calendar.monthrange(y, m)[1]:02d}"
        dests = list(group_of)
        outs, rets = [], []
        for mo in months:   # month by month so a busy route can't push later months off the page
            y, m = map(int, mo.split("-"))
            a, b = f"{mo}-01", f"{mo}-{calendar.monthrange(y, m)[1]:02d}"
            outs += self._award("explore", origins, dests, a, b, cabins, max_pages=5)
            rets += self._award("explore", dests, origins, shift(a, stay - 4), shift(b, stay + 4), cabins, max_pages=5)
        fares += pair_roundtrips(outs, rets, stay - 4, stay + 4, "explore", group_of)

        # Cash (economy): one sample date per destination-month, best seasons first,
        # so if the budget runs out it's the off-season months that get skipped.
        weights = self.cfg["scoring"].get("region_weights", {})
        tasks = []
        for code in ex["destinations"]:
            for mo in months:
                y, m = map(int, mo.split("-"))
                s, _ = data.season(code, m)
                if s == "P" and not ex.get("include_off_season"):
                    continue
                rank = data.SEASON_FACTOR[s] * weights.get(data.region(code), 0.8)
                tasks.append((-rank, code, mo))
        for _, code, mo in sorted(tasks):
            y, m = map(int, mo.split("-"))
            d = dt.date(y, m, 10)
            d += dt.timedelta(days=(1 - d.weekday()) % 7)   # next Tuesday: usually cheapest
            got = self._cash("explore", origins, data.expand([code]), d.isoformat(), "economy",
                             "roundtrip", shift(d.isoformat(), stay))
            for f in got:
                f.group = code
            fares += got
        return fares
