"""Writes the self-contained HTML dashboard."""
import datetime as dt
import json
from pathlib import Path

from . import data

TEMPLATE = Path(__file__).with_name("dashboard.html")


def _slim(f):
    d = f.to_dict()
    d["city"] = data.city(f.destination)
    d["ocity"] = data.city(f.origin)
    far = f.destination if data.region(f.destination) != "home" else f.origin
    d["region"] = data.region(far)
    d["program_name"] = data.program_name(f.program) if f.program else ""
    for k in ("typical_low", "typical_high", "value_index", "effective_usd"):
        d.pop(k, None)
    d = {k: v for k, v in d.items() if v not in (None, "")}
    return d


def _select(fares, per_leg=150, per_cell=2):
    """Keep the dashboard light: top fares per leg, and the best few per explorer cell."""
    from collections import Counter
    seen = Counter()
    out = []
    for f in fares:  # sorted by score
        k = (f.leg, f.group, f.depart[:7], f.cabin, f.kind) if f.leg == "explore" else (f.leg,)
        limit = per_cell if f.leg == "explore" else per_leg
        if seen[k] < limit:
            seen[k] += 1
            out.append(f)
    return out


def _hotels_payload(hotels, cfg):
    from . import hotels as hm
    hc = cfg.get("hotels", {})
    import datetime as _dt
    stays = []
    for st in hc.get("stays", []):
        out = (_dt.date.fromisoformat(st["check_in"]) + _dt.timedelta(days=st["nights"])).isoformat()
        stays.append({"id": st["id"], "city": st["city"], "check_in": st["check_in"],
                      "check_out": out, "nights": st["nights"]})
    per_stay = {}
    items = []
    for h in hotels:  # sorted by score
        if per_stay.get(h.stay, 0) >= 25:
            continue
        per_stay[h.stay] = per_stay.get(h.stay, 0) + 1
        d = h.to_dict()
        d["program"] = hm.PROGRAM_NAMES.get(h.brand, "")
        items.append({k: v for k, v in d.items() if v not in (None, "", [], {})})
    return {
        "stays": stays, "items": items,
        "threshold": hc.get("points_worth_it_cpp", 1.3),
        "portal": {"chase": hc.get("chase_portal_cpp", 1.0), "amex": hc.get("amex_portal_cpp", 0.7)},
    }


def write(fares, cfg, path, meta, hotels=()):
    ex = cfg.get("explore", {})
    balances = cfg.get("points", {})
    pools = {}
    for src in data.PROGRAMS:
        avail = data.points_available(src, balances)
        if avail:
            pools[src] = {"name": data.program_name(src), "points": avail, "funding": data.funding(src),
                         "cards": list(data.PROGRAMS[src][1].keys()), "ratios": dict(data.PROGRAMS[src][1])}
    explore_rows = []
    for code in ex.get("destinations", []):
        months = []
        for mo in ex.get("months", []):
            s, note = data.season(code, int(mo[5:]))
            months.append({"month": mo, "season": s})
        explore_rows.append({
            "code": code, "city": data.city(code), "region": data.region(code),
            "region_name": data.REGION_NAMES.get(data.region(code), ""),
            "note": data.season(code, 1)[1], "months": months,
        })
    seasons = []
    seen = set()
    for code in list(ex.get("destinations", [])) + [d for l in cfg["legs"] for d in l.get("destinations", [])]:
        c = data.country(code)
        if c in seen or c not in data.SEASONS:
            continue
        seen.add(c)
        seasons.append({"country": data.COUNTRY_NAMES.get(c, c.replace("_", " ").title()), "city": data.city(code),
                        "region": data.REGION_NAMES.get(data.region(code), ""),
                        "pattern": data.SEASONS[c][0], "note": data.SEASONS[c][1]})
    payload = {
        "generated": dt.datetime.now().strftime("%b %d, %Y %H:%M"),
        "meta": meta,
        "title": cfg.get("report", {}).get("title", "Flight deals"),
        "plan_title": cfg.get("report", {}).get("plan_title", "Trip plan"),
        "plan_mode": cfg.get("report", {}).get("plan", "sum"),   # "sum" legs, or compare "alternatives"
        "home_name": data.city(cfg.get("traveler", {}).get("home", "PDX")),
        "decent_cpp": cfg.get("points", {}).get("decent_cpp", 1.0),
        "legs": [{"id": l["id"], "name": l["name"],
                  "dates": l.get("dates") or [l["pattern"][0][2], l["pattern"][-1][2]] if "pattern" in l else l["dates"],
                  "cabin": l.get("cabin"), "trip": l.get("trip", "oneway"), "in_plan": l.get("in_plan", True),
                  "plan_program": l.get("plan_program"), "plan_latest": l.get("plan_latest", False)}
                 for l in cfg["legs"]],
        "balances": balances, "pools": pools,
        "alert_score": cfg.get("scoring", {}).get("alert_score", 80),
        "explore": {"rows": explore_rows, "months": ex.get("months", []),
                    "cabins": ex.get("cabins", ["economy"]), "stay": ex.get("stay_days", 14)},
        "seasons": seasons,
        "regions": data.REGION_NAMES,
        "fares": [_slim(f) for f in _select(fares)],
        "total_fares": len(fares),
        "hotels": _hotels_payload(hotels, cfg),
    }
    html = TEMPLATE.read_text().replace("/*__DATA__*/null", json.dumps(payload).replace("</", "<\\/"))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(html)
    return path
