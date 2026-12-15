"""Deal score (0-100): how good a fare is, adjusted for where and when.

    value      cash:  typical price / what you'd pay (incl. getting to the airport)
               award: cents-per-point / 1.4 (a solid redemption is ~1.4c+)
    x region   your preference weight from config.toml
    x season   good 1.0, shoulder 0.82, off-season 0.55
    x stops    -6% per stop (cash), small bonus for nonstop awards
    x points   awards you can't afford with your balances are heavily discounted
    x seat     business/first: lie-flat 1.15, extra recline 1.0, recliner 0.95,
               economy-style "business" 0.6 (see seats.py)

The product is squashed onto 0-100 so 50 ~ "typical price, good season,
favourite region" and 80+ ~ "about twice the usual value".
"""
import datetime as dt
import math
from collections import defaultdict
from statistics import median

from . import data, seats as seatinfo


def _far(f):
    return f.destination if data.region(f.destination) != "home" else f.origin


def _positioning(f, cfg):
    pos = cfg.get("traveler", {}).get("positioning", {})
    home = cfg.get("traveler", {}).get("home", "PDX")
    if home in (f.origin, f.destination):   # a flight to/from home is itself the positioning
        return 0.0
    cost = 0.0
    if f.origin in pos:
        cost += pos[f.origin] * (2 if f.trip == "roundtrip" else 1)
    if f.destination in pos and f.trip == "oneway":
        cost += pos[f.destination]
    return cost


def score_all(fares, cfg):
    balances = cfg.get("points", {})
    weights = cfg.get("scoring", {}).get("region_weights", {})

    # What the same trip costs in cash, per leg/country/cabin/trip/month, from live results.
    cash_ref = defaultdict(list)
    for f in fares:
        if f.kind == "cash":
            cash_ref[(f.leg, data.country(_far(f)), f.cabin, f.trip, f.depart[:7])].append(f.price_usd)

    for f in fares:
        far = _far(f)
        reasons = []
        month = dt.date.fromisoformat(f.depart).month
        if data.region(f.destination) == "home":
            f.season, f.season_note, sf = "G", "Flight home", 1.0
        else:
            f.season, f.season_note = data.season(f.destination, month)
            sf = data.SEASON_FACTOR[f.season]
        pref = weights.get(data.region(far), 0.8)
        pos = _positioning(f, cfg)
        if f.trip == "multicity":
            # baseline: a round trip to the South American entry city, plus ~10% for the extra stop
            typical = data.typical_price(f.origin, f.group or f.destination, f.cabin, "roundtrip") * 1.1
        else:
            typical = data.typical_price(f.origin, f.destination, f.cabin, f.trip)

        if f.kind == "cash":
            if f.typical_low and f.typical_high:
                typical = (f.typical_low + f.typical_high) / 2
            f.effective_usd = f.price_usd + pos
            f.value_index = typical / max(f.effective_usd, 1)
            stopf = max(0.8, 1 - 0.06 * (f.stops or 0))
            pct = round((1 - f.price_usd / typical) * 100)
            if pct >= 10:
                reasons.append(f"{pct}% below typical (${typical:,.0f})")
            elif pct <= -10:
                reasons.append(f"{-pct}% above typical (${typical:,.0f})")
            mult = 1.0
        else:
            ref = cash_ref.get((f.leg, data.country(far), f.cabin, f.trip, f.depart[:7]))
            cash_equiv = median(ref) if ref else typical
            taxes = f.price_usd or 0
            f.effective_usd = taxes + pos
            # value per card point (Amex -> Aeromexico is 1:1.6, so 94k AM = 58.75k Amex)
            ratios = list((data.PROGRAMS.get(f.program, ("", {}))[1] or {}).values()) or [1]
            card_pts = f.points / max(1, max(ratios))
            f.cpp = max(0.0, (cash_equiv - taxes - pos) / card_pts * 100)
            f.value_index = f.cpp / data.BENCHMARK_CPP
            stopf = 1.05 if f.stops == 0 else 1.0
            avail = data.points_available(f.program, balances)
            f.affordable = f.points <= avail
            reasons.append(f"{f.cpp:.1f}¢/pt vs ~${cash_equiv:,.0f} cash")
            if f.affordable:
                reasons.append("Fund with " + " + ".join(data.funding(f.program)))
                mult = 1.0
            else:
                short = f.points - avail
                if f.program == "alaska" and avail:
                    reasons.append(f"Short {short:,} Alaska points: you could buy them (Alaska often runs bonus sales)")
                elif avail:
                    reasons.append(f"Not enough points ({avail:,} available)")
                else:
                    reasons.append(f"{data.program_name(f.program)}: your cards don't transfer here")
                mult = 0.35
        if pos:
            reasons.append(f"+${pos:,.0f} to get to {f.origin if f.origin in cfg['traveler']['positioning'] else f.destination}")
        if f.season == "P":
            reasons.append("Off season: " + f.season_note)

        seatf = 1.0
        if f.cabin in ("business", "first") and f.trip != "multicity":
            seatf = f.seat_score or seatinfo.COMFORT.get(f.seat, 0.9)
            if f.seat == "basic":
                reasons.append("Economy-style seat sold as business (about 33\" legroom)")
            elif f.seat:
                reasons.append(seatinfo.LABEL[f.seat] + (" + lie-flat on part" if f.seat != "flat" and "lie-flat" in f.seat_detail else ""))
        x = f.value_index * pref * sf * stopf * mult * seatf
        f.score = round(100 * (1 - math.exp(-0.8 * x)), 1)
        f.reasons = reasons
    fares.sort(key=lambda f: -f.score)
    return fares


def best_per(fares, keyfn, n=1):
    out = defaultdict(list)
    for f in fares:  # already sorted by score
        k = keyfn(f)
        if len(out[k]) < n:
            out[k].append(f)
    return out
