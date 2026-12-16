"""Hotels: cash prices (Google Hotels via SerpApi) and how to pay with Amex / Chase points.

Ways to pay that are compared for every hotel:
  * cash
  * Chase Travel portal  (points worth `chase_portal_cpp`, set in config)
  * Amex Travel portal   (points worth `amex_portal_cpp`)
  * transfer to the hotel's own program when the brand is one your cards reach:
        Chase -> World of Hyatt 1:1, Marriott 1:1, IHG 1:1
        Amex  -> Hilton 1:2, Marriott 1:1, Choice 1:1

There's no public API for hotel award prices, so points prices are ESTIMATES:
Hyatt from its award chart (category guessed from the cash rate), the dynamic
programs from their usual cents-per-point. Always confirm on the chain's site
before transferring; transfers can't be undone.
"""
import math
import re
from dataclasses import dataclass, field, asdict
from statistics import median
from typing import Optional

# ---------------------------------------------------------------------------
# Brand detection
# ---------------------------------------------------------------------------
BRANDS = {
    "hyatt": r"hyatt|andaz|alila|thompson hotel|caption by|miraval|dream hotel|joie de vivre|destination by hyatt",
    "marriott": r"marriott|sheraton|westin|^w |\bw hotel|st\.? regis|ritz[- ]carlton|le m[eé]ridien|renaissance|"
                r"courtyard|four points|aloft|moxy|element |ac hotel|autograph collection|tribute portfolio|"
                r"luxury collection|fairfield|residence inn|edition|delta hotels|protea|springhill|towneplace|bulgari",
    "hilton": r"hilton|conrad|waldorf|doubletree|hampton|canopy|curio|tapestry|embassy suites|motto|\btru by|lxr|home2|homewood|signia|spark by",
    "ihg": r"intercontinental|holiday inn|crowne plaza|kimpton|hotel indigo|\bvoco|regent |six senses|even hotel|staybridge|candlewood|vignette|hualuxe",
    "choice": r"comfort inn|comfort suites|quality inn|clarion|ascend|cambria|sleep inn|econo lodge|everhome",
}
_BRAND_RE = {k: re.compile(v, re.I) for k, v in BRANDS.items()}


def detect_brand(name, country_region=""):
    for k, rx in _BRAND_RE.items():
        if rx.search(name):
            return k
    # Radisson belongs to Choice only in the Americas
    if re.search(r"radisson", name, re.I) and country_region in ("mexico", "central_america", "nicaragua", "south_america"):
        return "choice"
    return None


# Chains the cards can't reach. Hotels matching neither these nor BRANDS count as
# "local": independent or small regional places.
OTHER_CHAINS = re.compile(r"wyndham|ramada|best western|radisson|novotel|\bibis\b|mercure|sofitel|pullman|"
                          r"fiesta americana|fiesta inn|city express|one hotel|\bnh\b|meli[aá]|iberostar|riu |"
                          r"barcel[oó]|selina|sonesta|ghl|estelar|decameron|holiday|days inn|motel 6|la quinta|"
                          r"courtyard|sheraton|westin|four seasons|belmond|banyan|airbnb", re.I)


def is_local(h):
    return not h.brand and not OTHER_CHAINS.search(h.name)


PROGRAM_NAMES = {"hyatt": "World of Hyatt", "marriott": "Marriott Bonvoy", "hilton": "Hilton Honors",
                 "ihg": "IHG One Rewards", "choice": "Choice Privileges"}

# card -> hotel program transfer ratios (hotel points per card point)
TRANSFERS = {
    "hyatt": {"chase": 1.0},
    "marriott": {"amex": 1.0, "chase": 1.0},
    "hilton": {"amex": 2.0},
    "ihg": {"chase": 1.0},
    "choice": {"amex": 1.0},
}

# World of Hyatt standard award chart, points per night: off-peak / standard / peak
HYATT_CHART = {1: (3500, 5000, 6500), 2: (6500, 8000, 9500), 3: (9000, 12000, 15000),
               4: (12000, 15000, 18000), 5: (17000, 20000, 23000), 6: (21000, 25000, 29000),
               7: (25000, 30000, 35000), 8: (35000, 40000, 45000)}
# Rough value of a point in dynamically priced programs (cents)
DYNAMIC_CPP = {"marriott": 0.75, "hilton": 0.5, "ihg": 0.6, "choice": 0.6}
# Programs that give the 5th night free on award stays
FIFTH_NIGHT_FREE = {"marriott", "hilton"}


def hyatt_category(nightly_usd):
    for cat, cap in ((1, 110), (2, 160), (3, 230), (4, 310), (5, 420), (6, 560), (7, 760)):
        if nightly_usd < cap:
            return cat
    return 8


def award_points(brand, nightly_usd, nights):
    """Estimated total program points for the stay."""
    if brand == "hyatt":
        per = HYATT_CHART[hyatt_category(nightly_usd)][1]
    else:
        per = int(round(nightly_usd / (DYNAMIC_CPP[brand] / 100) / 500.0) * 500)
    paid_nights = nights - (nights // 5 if brand in FIFTH_NIGHT_FREE else 0)
    return per * paid_nights


@dataclass
class Hotel:
    stay: str
    city: str
    name: str
    check_in: str
    check_out: str
    nights: int
    nightly_usd: float
    total_usd: float
    rating: Optional[float] = None
    reviews: Optional[int] = None
    stars: Optional[int] = None
    kind: str = "hotel"
    link: str = ""
    thumbnail: str = ""
    source: str = "sample"
    brand: Optional[str] = None
    options: list = field(default_factory=list)   # ways to pay
    best: dict = field(default_factory=dict)
    recommend: str = ""
    score: float = 0.0
    lat: Optional[float] = None
    lon: Optional[float] = None
    local: bool = False   # independent / small regional hotel, not a big chain

    def to_dict(self):
        return asdict(self)


def pay_options(h, cfg):
    """List every way to pay for this stay, with the card points it would take."""
    bal = cfg.get("points", {})
    hc = cfg.get("hotels", {})
    opts = [{"how": "Cash", "usd": h.total_usd}]
    for card, key, default in (("chase", "chase_portal_cpp", 1.0), ("amex", "amex_portal_cpp", 0.7)):
        cpp = hc.get(key, default)
        if bal.get(card) and cpp:
            pts = int(math.ceil(h.total_usd / (cpp / 100) / 100) * 100)
            opts.append({"how": f"{card.title()} Travel", "card": card, "card_points": pts, "cpp": cpp,
                         "affordable": pts <= bal[card], "note": "Book through the card's travel site"})
    if h.brand:
        prog_pts = award_points(h.brand, h.nightly_usd, h.nights)
        for card, ratio in TRANSFERS[h.brand].items():
            if not bal.get(card):
                continue
            need = int(math.ceil(prog_pts / ratio / 1000) * 1000)
            note = f"{prog_pts:,} {PROGRAM_NAMES[h.brand]} pts (est.)"
            if h.brand == "hyatt":
                note += f", category {hyatt_category(h.nightly_usd)}"
            if h.brand in FIFTH_NIGHT_FREE and h.nights >= 5:
                note += ", 5th night free"
            opts.append({"how": f"{card.title()} → {PROGRAM_NAMES[h.brand]}", "card": card,
                         "card_points": need, "program_points": prog_pts,
                         "cpp": round(h.total_usd / need * 100, 2), "affordable": need <= bal[card],
                         "note": note, "estimate": True})
    return opts


def score_hotels(hotels, cfg):
    hc = cfg.get("hotels", {})
    threshold = hc.get("points_worth_it_cpp", 1.3)
    by_stay = {}
    for h in hotels:
        by_stay.setdefault(h.stay, []).append(h)
    for stay_hotels in by_stay.values():
        med = median(h.nightly_usd for h in stay_hotels)
        for h in stay_hotels:
            h.options = pay_options(h, cfg)
            pts = [o for o in h.options if o.get("card_points") and o["affordable"]]
            best_pts = max(pts, key=lambda o: o["cpp"], default=None)
            h.best = best_pts or {}
            if best_pts and best_pts["cpp"] >= threshold:
                h.recommend = f"Use points: {best_pts['how']} ({best_pts['cpp']:.1f}¢/pt)"
            else:
                h.recommend = "Pay cash: save points for flights"
            # A 4.9 from 30 reviews is weaker evidence than a 4.6 from 900: pull small
            # samples toward an average 4.2 before judging quality.
            n = h.reviews or 0
            rating = ((h.rating or 4.0) * n + 4.2 * 60) / (n + 60)
            quality = (rating / 4.4) ** 4 * (1 + 0.04 * ((h.stars or 3) - 3))
            if h.local:
                quality *= 1 + hc.get("local_bonus", 0.05)
            # cheaper than the city's median helps, but only up to a point: a $15 room
            # shouldn't beat a well-rated $70 hotel on price alone
            value = max(min(med / h.nightly_usd, hc.get("max_price_edge", 1.3)), (best_pts["cpp"] / 1.4) if best_pts else 0)
            h.score = round(100 * (1 - math.exp(-0.8 * quality * value)), 1)
    hotels.sort(key=lambda h: -h.score)
    return hotels


def run_hotels(cfg, provider, errors, paused=None):
    """Search every stay in config: one general query plus one per hotel chain."""
    import datetime as dt
    hc = cfg.get("hotels", {})
    budget = cfg.get("budget", {}).get("max_hotel_searches", 40)
    default_chains = hc.get("chain_queries", ["Hyatt", "Marriott", "Hilton", "IHG"])
    local_q = hc.get("local_query", "boutique hotels in {where}")
    found = {}
    skipped = 0
    for stay in hc.get("stays", []):
        stay_hotels = []
        nights = stay["nights"]
        check_out = (dt.date.fromisoformat(stay["check_in"]) + dt.timedelta(days=nights)).isoformat()
        where = stay.get("query", stay["city"])
        chains = stay.get("chains", default_chains)
        queries = [(f"hotels in {where}", "general")] + [(f"{c} hotels in {where}", "chain") for c in chains]
        if local_q and stay.get("local", True):
            queries.append((local_q.format(where=where), "local"))
        general = set()
        for q, kind in queries:
            if provider.calls >= budget:
                skipped += 1
                continue
            # Small local places often have no official star rating, so the local search
            # skips the star filter and leans on reviews instead.
            stars_filter = "" if kind == "local" else hc.get("hotel_class", "3,4,5")
            try:
                got = provider.search(stay, q, stay["check_in"], check_out, nights,
                                      hc.get("adults", 1), stars_filter)
            except Exception as e:
                from .providers.http import RateLimited
                if isinstance(e, RateLimited):
                    if paused is not None:
                        paused.append(q)
                else:
                    errors.append(str(e))
                continue
            min_stars = min(int(x) for x in str(hc.get("hotel_class", "3")).split(",") if x.strip())
            for h in got:
                if h.rating is not None and h.rating < hc.get("min_rating", 3.8):
                    continue
                # Google sometimes returns hostels and rentals despite the star filter.
                if re.search(r"hostel|hostal|backpacker|dorm|socialtel|selina|viajero|kokopelli|wild rover|pariwana|loki", h.name, re.I):
                    continue
                h.brand = detect_brand(h.name, stay.get("region", ""))
                h.local = is_local(h)
                if kind == "local":
                    # "nothing too sketchy": well reviewed by plenty of people, and a real hotel
                    if (h.rating or 0) < hc.get("local_min_rating", 4.4) or (h.reviews or 0) < hc.get("local_min_reviews", 80):
                        continue
                    if h.kind not in ("hotel", "", None):
                        continue
                elif h.stars is not None and h.stars < min_stars:
                    continue
                stay_hotels.append(h)
                if kind == "general":
                    general.add(id(h))
        # A chain search ("Hyatt hotels in Cusco") returns that chain's nearest hotel
        # even if it's in another city, so drop anything far from the stay's centre
        # (the median position of the general search's results).
        pts = [(h.lat, h.lon) for h in stay_hotels if h.lat is not None and id(h) in general] \
            or [(h.lat, h.lon) for h in stay_hotels if h.lat is not None]
        max_km = stay.get("max_km", hc.get("max_km", 15))
        if pts:
            clat = sorted(p[0] for p in pts)[len(pts) // 2]
            clon = sorted(p[1] for p in pts)[len(pts) // 2]
        for h in stay_hotels:
            if pts and h.lat is not None and _km(h.lat, h.lon, clat, clon) > max_km:
                continue
            k = (h.stay, h.name.lower())
            if k not in found or h.total_usd < found[k].total_usd:
                found[k] = h
    return list(found.values()), skipped


def _km(lat1, lon1, lat2, lon2):
    import math
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))
