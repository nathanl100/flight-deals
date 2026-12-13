import os

from .sample import SampleCash, SampleAward


def get_providers(force_sample=False, cache_hours=20):
    """Pick live providers when API keys exist, else sample data."""
    cash = award = None
    if not force_sample and os.environ.get("SERPAPI_API_KEY"):
        from .serpapi import SerpApiCash
        cash = SerpApiCash(os.environ["SERPAPI_API_KEY"], cache_hours)
    if not force_sample and os.environ.get("SEATS_AERO_API_KEY"):
        from .seatsaero import SeatsAeroAward
        award = SeatsAeroAward(os.environ["SEATS_AERO_API_KEY"], cache_hours)
    return cash or SampleCash(), award or SampleAward()


def get_hotel_provider(force_sample=False, cache_hours=20):
    if not force_sample and os.environ.get("SERPAPI_API_KEY"):
        from .hotels_serpapi import SerpApiHotels
        return SerpApiHotels(os.environ["SERPAPI_API_KEY"], cache_hours)
    from .hotels_sample import SampleHotels
    return SampleHotels()
