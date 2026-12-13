"""Made-up hotels so the Hotels tab works without an API key. Tagged source='sample'."""
import datetime as dt
import hashlib
import random
import urllib.parse

from ..hotels import Hotel

BASE_NIGHTLY = {
    "Taipei": 150, "Tokyo": 240, "Kyoto": 220, "Osaka": 170, "Bangkok": 95, "Ho Chi Minh City": 80,
    "Hanoi": 75, "Siem Reap": 65, "Manila": 95, "Bali": 95, "Singapore": 260, "Kuala Lumpur": 85,
    "Granada": 75, "San Juan del Sur": 95, "Managua": 70, "Mexico City": 140, "Oaxaca": 120,
    "Lima": 115, "Medellín": 90, "San José": 110, "Antigua": 120,
}
NAMES = {
    "hyatt": ["Park Hyatt {c}", "Grand Hyatt {c}", "Hyatt Regency {c}", "Hyatt Place {c}", "Andaz {c}"],
    "marriott": ["{c} Marriott Hotel", "Sheraton {c}", "Courtyard {c}", "Westin {c}", "Moxy {c}"],
    "hilton": ["Hilton {c}", "Conrad {c}", "DoubleTree by Hilton {c}", "Hampton by Hilton {c}"],
    "ihg": ["InterContinental {c}", "Holiday Inn {c}", "Hotel Indigo {c}", "Kimpton {c}"],
    None: ["The Lantern House", "Old Town Courtyard Inn", "Garden Terrace Hotel", "{c} Central Suites",
           "Riverside Boutique Hotel", "Casa Jardín", "The Atelier Rooms", "Harbour View Lodge"],
}
TIER = {"Park Hyatt": 3.2, "Grand Hyatt": 1.9, "Conrad": 2.4, "InterContinental": 1.9, "Andaz": 2.1,
        "Westin": 1.6, "Kimpton": 1.6, "Sheraton": 1.3, "Hilton": 1.4, "Marriott": 1.4, "Hyatt Regency": 1.5,
        "Hotel Indigo": 1.2, "Hyatt Place": 0.95, "Courtyard": 0.95, "DoubleTree": 1.0, "Moxy": 0.8,
        "Holiday Inn": 0.8, "Hampton": 0.75}


def _rng(*parts):
    return random.Random(int(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))


class SampleHotels:
    name = "sample"
    live = False

    def __init__(self):
        self.calls = 0

    def search(self, stay, query, check_in, check_out, nights, adults=1, hotel_class="3,4,5"):
        self.calls += 1
        c = stay["city"]
        base = BASE_NIGHTLY.get(c, 120)
        d = dt.date.fromisoformat(check_in)
        if c in ("Tokyo", "Kyoto", "Osaka") and (3, 20) <= (d.month, d.day) <= (4, 10):
            base *= 1.35  # cherry blossom season
        r = _rng(c, check_in, query)
        brand_q = next((b for b in ("hyatt", "marriott", "hilton", "ihg") if b in query.lower()), "all")
        pools = [brand_q] if brand_q != "all" else [None, None, None, "hyatt", "marriott", "hilton", "ihg"]
        out, used = [], set()
        for _ in range(6 if brand_q != "all" else 10):
            pool = NAMES[r.choice(pools)]
            name = r.choice(pool).format(c=c)
            if name in used:
                continue
            used.add(name)
            hr = _rng(c, check_in, name)
            tier = next((v for k, v in TIER.items() if k in name), hr.uniform(0.5, 1.4))
            nightly = round(base * tier * hr.uniform(0.8, 1.2))
            if hr.random() < 0.07:
                nightly = round(nightly * 0.65)  # sale rate
            stars = 5 if tier >= 1.8 else 4 if tier >= 1.0 else 3
            out.append(Hotel(
                stay=stay["id"], city=c, name=name, check_in=check_in, check_out=check_out, nights=nights,
                nightly_usd=float(nightly), total_usd=round(nightly * nights * 1.15, 2),
                rating=round(min(4.9, hr.uniform(3.9, 4.5) + (tier - 1) * 0.15), 1),
                reviews=hr.randint(150, 6000), stars=stars, source=self.name,
                link="https://www.google.com/travel/search?q=" + urllib.parse.quote(f"{name} {check_in}"),
            ))
        return out
