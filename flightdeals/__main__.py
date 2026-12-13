"""Command line: python -m flightdeals [options]"""
import argparse
import json
import os
import sys

from . import alerts, config, report, scoring
from . import hotels as hotel_mod
from .providers import get_hotel_provider, get_providers
from .search import Runner


def main(argv=None):
    p = argparse.ArgumentParser(prog="flightdeals", description="Find the best flight and award deals.")
    p.add_argument("--config", help="path to config.toml")
    p.add_argument("--sample", action="store_true", help="use sample data even if API keys are set")
    p.add_argument("--legs", help="comma-separated leg ids to search (default: all)")
    p.add_argument("--no-explore", action="store_true", help="skip the flexible-date explorer")
    p.add_argument("--explore-only", action="store_true", help="only run the explorer")
    p.add_argument("--no-hotels", action="store_true", help="skip hotel searches")
    p.add_argument("--hotels-only", action="store_true", help="only search hotels")
    p.add_argument("--max-cash", type=int, help="override the cash-search budget for this run")
    p.add_argument("--out", default=str(config.ROOT / "output" / "dashboard.html"))
    p.add_argument("--top", type=int, default=5, help="picks to print per leg")
    args = p.parse_args(argv)

    config.load_env()
    cfg = config.load(args.config)
    if args.max_cash is not None:
        cfg["budget"]["max_cash_searches"] = args.max_cash
    cash, award = get_providers(args.sample, cfg["budget"].get("cache_hours", 20))
    missing = [n for n, prov in (("SerpApi", cash), ("seats.aero", award)) if not prov.live]
    if missing:
        print(f"Using SAMPLE data for: {', '.join(missing)} (no API key set).\n")

    runner = Runner(cfg, cash, award)
    fares = []
    if not args.explore_only and not args.hotels_only:
        wanted = set(args.legs.split(",")) if args.legs else None
        for leg in cfg["legs"]:
            if wanted and leg["id"] not in wanted:
                continue
            got = runner.run_leg(leg)
            print(f"  {leg['name']}: {len(got)} fares")
            fares += got
    if not args.no_explore and not args.legs and not args.hotels_only:
        got = runner.run_explore()
        print(f"  Flexible-date explorer: {len(got)} fares")
        fares += got

    fares = scoring.score_all(fares, cfg)

    hotel_prov = get_hotel_provider(args.sample, cfg["budget"].get("cache_hours", 20))
    hotel_list, hotel_skipped = [], 0
    if not args.no_hotels and not args.legs and not args.explore_only:
        hotel_list, hotel_skipped = hotel_mod.run_hotels(cfg, hotel_prov, runner.errors)
        hotel_list = hotel_mod.score_hotels(hotel_list, cfg)
        print(f"  Hotels: {len(hotel_list)} properties")

    # Terminal summary
    best = scoring.best_per(fares, lambda f: f.leg, args.top)
    for leg in cfg["legs"] + [{"id": "explore", "name": "Flexible-date explorer"}]:
        picks = best.get(leg["id"])
        if not picks:
            continue
        print(f"\n== {leg['name']} ==")
        for f in picks:
            print("  " + alerts.describe(f))

    if hotel_list:
        print("\n== Hotels: top pick per stay ==")
        for picks in scoring.best_per(hotel_list, lambda h: h.stay, 1).values():
            h = picks[0]
            print(f"  [{h.score:.0f}] {h.city}: {h.name} ${h.nightly_usd:,.0f}/night "
                  f"(${h.total_usd:,.0f} total). {h.recommend}")

    new = alerts.find_new_deals(fares, cfg["scoring"].get("alert_score", 80))
    if new:
        print(f"\n** {len(new)} new deal(s) since last run **")
        for f, why in new[:15]:
            print(f"  ({why}) " + alerts.describe(f))
    with open(config.ROOT / "output" / "alerts.json", "w") as fh:
        json.dump([{"why": why, **f.to_dict()} for f, why in new], fh, indent=1)

    meta = {
        "sample": bool(missing), "missing": missing,
        "cash_source": "Google Flights via SerpApi" if cash.live else "sample data",
        "award_source": "seats.aero" if award.live else "sample data",
        "cash_calls": cash.calls, "award_calls": award.calls,
        "skipped": runner.skipped, "errors": runner.errors[:5],
        "hotel_source": "Google Hotels via SerpApi" if hotel_prov.live else "sample data",
        "hotel_calls": hotel_prov.calls, "hotel_skipped": hotel_skipped,
    }
    out = report.write(fares, cfg, args.out, meta, hotel_list)
    print(f"\nDashboard: {out}")
    print(f"Searches: {cash.calls} cash, {award.calls} award"
          + (f", {runner.skipped} skipped (budget)" if runner.skipped else ""))
    if runner.errors:
        print(f"{len(runner.errors)} search error(s); first: {runner.errors[0]}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
