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


def write(fares, cfg, path, meta):
    ex = cfg.get("explore", {})
    balances = cfg.get("points", {})
    pools = {}
    for src in data.PROGRAMS:
        avail = data.points_available(src, balances)
        if avail:
            pools[src] = {"name": data.program_name(src), "points": avail, "funding": data.funding(src)}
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
        "legs": [{"id": l["id"], "name": l["name"], "dates": l["dates"], "cabin": l.get("cabin"),
                  "trip": l.get("trip", "oneway")} for l in cfg["legs"]],
        "balances": balances, "pools": pools,
        "alert_score": cfg.get("scoring", {}).get("alert_score", 80),
        "explore": {"rows": explore_rows, "months": ex.get("months", []),
                    "cabins": ex.get("cabins", ["economy"]), "stay": ex.get("stay_days", 14)},
        "seasons": seasons,
        "regions": data.REGION_NAMES,
        "fares": [_slim(f) for f in _select(fares)],
        "total_fares": len(fares),
    }
    html = TEMPLATE.read_text().replace("/*__DATA__*/null", json.dumps(payload).replace("</", "<\\/"))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(html)
    return path
