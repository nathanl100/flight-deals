"""Compare this run with the last one and list deals worth telling you about."""
import json

from .config import ROOT

STATE = ROOT / "output" / "last_run.json"


def _cost(f):
    return f.points if f.kind == "award" else f.price_usd


def find_new_deals(fares, threshold, live_only=False, state=None):
    state = state or STATE
    prev = json.loads(state.read_text()) if state.exists() else {}
    alerts, seen = [], set()
    for f in fares:
        if f.score < threshold or (f.kind == "award" and not f.affordable):
            continue
        if live_only and f.source == "sample":
            continue
        group = (f.leg, f.kind, f.destination, f.cabin, f.group, f.depart[:7] if f.leg == "explore" else "")
        if group in seen:   # one alert per destination per leg is enough
            continue
        old = prev.get(f.key())
        if old is None:
            alerts.append((f, "new"))
            seen.add(group)
        elif _cost(f) <= old * 0.9:
            alerts.append((f, f"dropped from {old:,.0f}"))
            seen.add(group)
    state.parent.mkdir(exist_ok=True)
    state.write_text(json.dumps({f.key(): _cost(f) for f in fares}))
    return alerts


def describe(f):
    from . import data
    cost = (f"{f.points:,} {data.program_name(f.program)} pts + " + (f"${f.price_usd:,.0f}" if f.price_usd is not None else "taxes")
            if f.kind == "award" else f"${f.price_usd:,.0f}")
    when = f.depart + (f" → {f.return_date}" if f.return_date else "")
    where = f.route or f"{f.origin}→{f.destination} ({data.city(f.destination)})"
    return (f"[{f.score:.0f}] {where} {when} "
            f"{f.cabin}: {cost}. {'; '.join(f.reasons[:2])}")
