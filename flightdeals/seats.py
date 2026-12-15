"""What the seat is actually like in business/first, not just the cabin name.

Sources, best first:
  1. Google Flights' own label for the flight ("Lie flat seat", "Extra reclining
     seat", "Standard recliner seat", or only a legroom figure, which on
     Avianca's narrowbodies means an economy seat with the middle left empty).
     Labels seen in any cash search are remembered by flight number, so points
     itineraries on the same flights get the same label.
  2. A guess from the airline and aircraft type (marked as a guess).

Seat types, best to worst:
  flat       lie-flat bed
  recliner+  wide recliner with extra recline (often a leg rest)
  recliner   standard domestic-first-style recliner
  basic      economy-style seat sold as "business" (e.g. Avianca A320s, 33" legroom)
"""
import re

RANK = {"flat": 4, "recliner+": 3, "recliner": 2, "basic": 1, "": 0}
# Multiplier on the deal score for business/first fares.
COMFORT = {"flat": 1.15, "recliner+": 1.0, "recliner": 0.95, "basic": 0.6, "": 0.9}
LABEL = {"flat": "Lie-flat", "recliner+": "Extra-recline seat", "recliner": "Recliner",
         "basic": "Economy-style seat", "": "Seat unknown"}

# Flight number ("AM646") -> seat type, from Google Flights labels seen this run.
KNOWN = {}

WIDEBODY = re.compile(r"\b(787|777|767|747|A33\d|A34\d|A35\d|A38\d|330|340|350|380)", re.I)


def norm_flight(fn):
    return re.sub(r"\s+", "", fn or "").upper()


def from_google(extensions):
    """Seat type from a Google Flights segment's extensions, or ''."""
    ext = " | ".join(extensions or []).lower()
    if "lie flat" in ext or "suite" in ext:
        return "flat"
    if "angled flat" in ext:
        return "recliner+"
    if "extra reclining" in ext:
        return "recliner+"
    if "recliner" in ext:
        return "recliner"
    if "legroom" in ext:          # no seat feature at all, just legroom
        return "basic"
    return ""


def guess(flight_number, aircraft):
    """Best guess from airline + aircraft when Google hasn't labelled the flight."""
    fn = norm_flight(flight_number)
    airline = fn[:2]
    ac = aircraft or ""
    if WIDEBODY.search(ac):
        return "flat"
    if airline == "AV":                                   # Avianca narrowbody "business"
        return "basic"
    if airline == "UA" and re.search(r"757-?2", ac):      # United's international 757-200s
        return "flat"
    if airline in ("AM", "CM", "LA"):                     # Aeromexico/Copa/LATAM narrowbody business
        return "recliner+" if airline == "AM" else "recliner"
    return "recliner"


def seat_for(flight_number, aircraft):
    """(type, guessed?) for one flight."""
    fn = norm_flight(flight_number)
    if KNOWN.get(fn):
        return KNOWN[fn], False
    return guess(fn, aircraft), True


def summarize(segments):
    """segments: [(flight_number, aircraft, minutes)].
    Returns (seat, detail, comfort): the seat on the longest flight, every flight
    listed, and comfort weighted by time on each flight (so a recliner to Mexico
    City plus a lie-flat to LA scores between the two)."""
    if not segments:
        return "", "", None
    parts, longest, tot, wsum = [], None, 0, 0.0
    for fn, ac, mins in segments:
        st, g = seat_for(fn, ac)
        short_ac = re.sub(r"\s*Passenger", "", ac or "").strip()
        parts.append(f"{norm_flight(fn)} {short_ac}: {LABEL[st].lower()}{' (guess)' if g else ''}")
        m = mins or 60
        tot += m
        wsum += m * COMFORT[st]
        if longest is None or m > longest[1]:
            longest = (st, m)
    return longest[0], " · ".join(parts), round(wsum / tot, 3)
