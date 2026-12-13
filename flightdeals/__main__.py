"""Command line: python -m flightdeals [options]"""
import argparse
import datetime as dt
import json
import sys

from . import alerts, config, report, scoring
from . import hotels as hotel_mod
from .providers import get_all
from .search import Runner


def main(argv=None):
    p = argparse.ArgumentParser(prog="flightdeals", description="Find the best flight, award and hotel deals.")
    p.add_argument("--config", help="path to config.toml")
    p.add_argument("--sample", action="store_true", help="use made-up sample data even if API keys are set")
    p.add_argument("--legs", help="comma-separated leg ids to search (default: all)")
    p.add_argument("--no-explore", action="store_true", help="skip the flexible-date explorer")
    p.add_argument("--explore-only", action="store_true", help="only run the explorer")
    p.add_argument("--no-hotels", action="store_true", help="skip hotel searches")
    p.add_argument("--hotels-only", action="store_true", help="only search hotels")
    p.add_argument("--wait", action="store_true",
                   help="if SerpApi's hourly limit is hit, wait and keep going instead of stopping")
    p.add_argument("--max-cash", type=int, help="override the cash-search budget for this run")
    p.add_argument("--out", default=str(config.ROOT / "output" / "dashboard.html"))
    p.add_argument("--top", type=int, default=5, help="picks to print per leg")
    args = p.parse_args(argv)

    config.load_env()
    cfg = config.load(args.config)
    if args.max_cash is not None:
        cfg["budget"]["max_cash_searches"] = args.max_cash
    src = get_all(cfg, args.sample, args.wait)
    cash, award, hotel_prov, limiter = src["cash"], src["award"], src["hotels"], src["limiter"]

    if src["mode"] == "sample":
        print("No API keys set: using made-up SAMPLE data.\n")
    for name in src["off"]:
        what = "cash flight prices and hotels" if name == "SerpApi" else "points (award) seats"
        print(f"{name} not connected: skipping {what}.")
    acct = src["account"] or {}
    if acct.get("error"):
        print(f"Couldn't read SerpApi account limits ({acct['error']}); assuming "
              f"{limiter.per_hour}/hour.")
    elif acct:
        print(f"SerpApi: {acct.get('month_left')} searches left this month, "
              f"{acct.get('this_hour') or 0} of {acct.get('per_hour')} used this hour.")

    runner = Runner(cfg, cash, award)
    fares, hotel_list, hotel_paused, hotel_skipped = [], [], [], 0
    do_legs = not args.explore_only and not args.hotels_only
    do_hotels = not args.no_hotels and not args.legs and not args.explore_only and hotel_prov
    do_explore = not args.no_explore and not args.legs and not args.hotels_only

    # Most urgent first, so if the hourly limit is reached it's the explorer that waits.
    if do_legs:
        wanted = set(args.legs.split(",")) if args.legs else None
        for leg in cfg["legs"]:
            if wanted and leg["id"] not in wanted:
                continue
            got = runner.run_leg(leg)
            print(f"  {leg['name']}: {len(got)} fares")
            fares += got
    if do_hotels:
        hotel_list, hotel_skipped = hotel_mod.run_hotels(cfg, hotel_prov, runner.errors, hotel_paused)
        hotel_list = hotel_mod.score_hotels(hotel_list, cfg)
        print(f"  Hotels: {len(hotel_list)} properties")
    if do_explore:
        got = runner.run_explore()
        print(f"  Flexible-date explorer: {len(got)} fares")
        fares += got

    fares = scoring.score_all(fares, cfg)

    # Terminal summary
    best = scoring.best_per(fares, lambda f: f.leg, args.top)
    plans = list(dict.fromkeys(l.get("plan", "") for l in cfg["legs"]))
    for leg in cfg["legs"] + [{"id": "explore", "name": "Flexible-date explorer"}]:
        picks = best.get(leg["id"])
        if picks:
            tag = f" [{leg['plan']}]" if len(plans) > 1 and leg.get("plan") else ""
            print(f"\n== {leg['name']}{tag} ==")
            for f in picks:
                print("  " + alerts.describe(f))
            for f in scoring.pinned(fares, leg, picks):
                print("  (always shown) " + alerts.describe(f))
    if len(plans) > 1:
        print("\n== Plans compared: cheapest cash fare per leg ==")
        for plan in plans:
            legs = [l for l in cfg["legs"] if l.get("plan", "") == plan]
            cheapest = [min((f.price_usd for f in fares if f.leg == l["id"] and f.kind == "cash"
                             and f.price_usd), default=None) for l in legs]
            found = [c for c in cheapest if c is not None]
            gap = f" ({len(cheapest) - len(found)} leg(s) not searched yet)" if len(found) < len(cheapest) else ""
            print(f"  {plan or 'Trip'}: ${sum(found):,.0f} over {len(found)} leg(s){gap}")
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
    (config.ROOT / "output").mkdir(exist_ok=True)
    with open(config.ROOT / "output" / "alerts.json", "w") as fh:
        json.dump([{"why": why, **f.to_dict()} for f, why in new], fh, indent=1)

    paused = runner.paused + len(hotel_paused)
    resume = None
    if paused and limiter and limiter.resume_at:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(cfg.get("traveler", {}).get("timezone", "America/Los_Angeles"))
        resume = dt.datetime.fromtimestamp(limiter.resume_at, tz).strftime("%-I:%M %p %Z")
    live = src["mode"] == "live"
    meta = {
        "sample": src["mode"] == "sample", "off": src["off"],
        "cash_source": "Google Flights via SerpApi" if live and cash else "sample data" if not live else "not connected",
        "award_source": "seats.aero" if live and award else "sample data" if not live else "not connected",
        "hotel_source": "Google Hotels via SerpApi" if live and hotel_prov else "sample data" if not live else "not connected",
        "cash_calls": cash.calls if cash else 0, "award_calls": award.calls if award else 0,
        "hotel_calls": hotel_prov.calls if hotel_prov else 0,
        "skipped": runner.skipped, "hotel_skipped": hotel_skipped,
        "paused": paused, "resume_at": resume,
        "monthly_left": limiter.monthly_left if limiter else None,
        "errors": runner.errors[:5],
    }
    out = report.write(fares, cfg, args.out, meta, hotel_list)
    print(f"\nDashboard: {out}")
    print(f"Searches made: {meta['cash_calls']} flight, {meta['hotel_calls']} hotel, {meta['award_calls']} award"
          + (f"; {runner.skipped + hotel_skipped} skipped (run budget)" if runner.skipped + hotel_skipped else ""))
    if paused:
        why = "monthly allowance is used up" if limiter and limiter.monthly_left is not None and limiter.monthly_left <= 0 \
            else f"hourly limit ({limiter.per_hour}/hour) was reached"
        print(f"\nPaused: SerpApi's {why}, so {paused} searches are still to do.")
        if resume:
            print(f"Run the same command again after {resume}: finished searches are cached for "
                  f"{cfg['budget'].get('cache_hours', 20)}h and won't be repeated or charged again."
                  " (Or use --wait to have it wait and continue on its own.)")
    if runner.errors:
        print(f"{len(runner.errors)} search error(s); first: {runner.errors[0]}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
