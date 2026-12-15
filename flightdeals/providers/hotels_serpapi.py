"""Hotel prices from Google Hotels via SerpApi (same key as flights)."""
from ..hotels import Hotel
from .http import get_json

URL = "https://serpapi.com/search.json"


class SerpApiHotels:
    name = "serpapi"
    live = True

    def __init__(self, key, cache_hours=20, limiter=None):
        self.key, self.cache_hours, self.calls, self.limiter = key, cache_hours, 0, limiter

    def search(self, stay, query, check_in, check_out, nights, adults=1, hotel_class="3,4,5"):
        params = {"engine": "google_hotels", "q": query, "check_in_date": check_in,
                  "check_out_date": check_out, "adults": adults, "currency": "USD",
                  "gl": "us", "hl": "en", "api_key": self.key}
        if hotel_class:
            params["hotel_class"] = hotel_class
        data, cached = get_json(URL, params, cache_hours=self.cache_hours, limiter=self.limiter)
        if not cached:
            self.calls += 1
        if data.get("error"):
            if "hasn't returned any results" in data["error"]:
                return []
            raise RuntimeError(f"SerpApi hotels: {data['error']}")
        out = []
        for p in data.get("properties") or []:
            nightly = (p.get("rate_per_night") or {}).get("extracted_lowest")
            total = (p.get("total_rate") or {}).get("extracted_lowest")
            if not nightly:
                continue
            imgs = p.get("images") or [{}]
            out.append(Hotel(
                stay=stay["id"], city=stay["city"], name=p.get("name", "?"),
                check_in=check_in, check_out=check_out, nights=nights,
                nightly_usd=float(nightly), total_usd=float(total or nightly * nights),
                rating=p.get("overall_rating"), reviews=p.get("reviews"),
                stars=p.get("extracted_hotel_class"), kind=p.get("type", "hotel"),
                link=p.get("link") or p.get("serpapi_property_details_link", ""),
                thumbnail=imgs[0].get("thumbnail", ""), source=self.name,
                lat=(p.get("gps_coordinates") or {}).get("latitude"),
                lon=(p.get("gps_coordinates") or {}).get("longitude"),
            ))
        return out
