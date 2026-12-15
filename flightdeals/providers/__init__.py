import os

from .sample import SampleCash, SampleAward

SERPAPI_ACCOUNT_URL = "https://serpapi.com/account.json"


def serpapi_account(key):
    """Plan limits and usage from SerpApi's account endpoint (free; doesn't use a search)."""
    from .http import get_json
    try:
        data, _ = get_json(SERPAPI_ACCOUNT_URL, {"api_key": key})
    except Exception as e:
        return {"error": str(e)}
    return {
        "plan": data.get("plan_name") or data.get("plan_id"),
        "per_hour": data.get("account_rate_limit_per_hour"),
        "this_hour": data.get("this_hour_searches"),
        "month_left": data.get("total_searches_left", data.get("plan_searches_left")),
        "per_month": data.get("searches_per_month"),
        "month_used": data.get("this_month_usage"),
    }


def get_all(cfg, force_sample=False, wait=False, log=print):
    """Choose data sources.

    * No keys at all (or --sample): everything uses made-up sample data, as a demo.
    * Any key set: live mode. A part whose key is missing is switched off, not faked,
      so sample prices never mix with real ones.
    """
    serp_key = os.environ.get("SERPAPI_API_KEY")
    seats_key = os.environ.get("SEATS_AERO_API_KEY")
    hours = cfg["budget"].get("cache_hours", 20)
    if force_sample or not (serp_key or seats_key):
        from .hotels_sample import SampleHotels
        return {"mode": "sample", "cash": SampleCash(), "award": SampleAward(), "hotels": SampleHotels(),
                "off": [], "limiter": None, "account": None}

    out = {"mode": "live", "cash": None, "award": None, "hotels": None, "off": [], "limiter": None, "account": None}
    if serp_key:
        from .http import RateLimiter
        from .hotels_serpapi import SerpApiHotels
        from .serpapi import SerpApiCash
        acct = serpapi_account(serp_key)
        per_hour = acct.get("per_hour") or cfg["budget"].get("serpapi_per_hour", 200)
        limiter = RateLimiter("SerpApi", int(per_hour), wait=wait, monthly_left=acct.get("month_left"), log=log)
        if acct.get("this_hour") is not None:
            limiter.seed(int(acct["this_hour"]))
        out.update(account=acct, limiter=limiter,
                   cash=SerpApiCash(serp_key, hours, limiter), hotels=SerpApiHotels(serp_key, hours, limiter))
    else:
        out["off"].append("SerpApi")
    if seats_key:
        from .seatsaero import SeatsAeroAward
        out["award"] = SeatsAeroAward(seats_key, hours, cfg.get("budget", {}).get("max_trip_lookups", 40))
    else:
        out["off"].append("seats.aero")
    return out
