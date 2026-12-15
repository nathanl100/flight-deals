"""Reference data: airports, seasons, typical prices and points programs.

Everything here is a rough, hand-maintained baseline. Live API results override
the typical prices when they are available (SerpApi returns Google's own
"typical price range" for each search).
"""

# Airport -> (city, country key, region key)
AIRPORTS = {
    # Home + West Coast
    "PDX": ("Portland", "us", "home"), "SEA": ("Seattle", "us", "home"),
    "SFO": ("San Francisco", "us", "home"), "LAX": ("Los Angeles", "us", "home"),
    "YVR": ("Vancouver", "ca", "home"), "BOI": ("Boise", "us", "home"),
    "IAH": ("Houston", "us", "home"), "MIA": ("Miami", "us", "home"), "ATL": ("Atlanta", "us", "home"),
    "JFK": ("New York JFK", "us", "home"), "DFW": ("Dallas", "us", "home"),
    # Taiwan / Japan / Hong Kong
    "TPE": ("Taipei", "taiwan", "taiwan"), "KHH": ("Kaohsiung", "taiwan", "taiwan"),
    "NRT": ("Tokyo Narita", "japan", "japan"), "HND": ("Tokyo Haneda", "japan", "japan"),
    "KIX": ("Osaka", "japan", "japan"), "FUK": ("Fukuoka", "japan", "japan"),
    "HKG": ("Hong Kong", "hongkong", "seasia"),
    # Southeast Asia
    "BKK": ("Bangkok", "thailand", "seasia"), "HKT": ("Phuket", "thailand", "seasia"),
    "CNX": ("Chiang Mai", "thailand_north", "seasia"),
    "SGN": ("Ho Chi Minh City", "vietnam_south", "seasia"), "HAN": ("Hanoi", "vietnam_north", "seasia"),
    "DAD": ("Da Nang", "vietnam_central", "seasia"),
    "PNH": ("Phnom Penh", "cambodia", "seasia"), "REP": ("Siem Reap", "cambodia", "seasia"),
    "MNL": ("Manila", "philippines", "seasia"), "CEB": ("Cebu", "philippines", "seasia"),
    "DPS": ("Bali", "bali", "seasia"), "SIN": ("Singapore", "singapore", "seasia"),
    "KUL": ("Kuala Lumpur", "malaysia", "seasia"),
    # Nicaragua / Central America / Mexico
    "MGA": ("Managua", "nicaragua", "nicaragua"),
    "HNL": ("Honolulu (Oahu)", "hawaii", "hawaii"),
    "OGG": ("Kahului (Maui)", "hawaii", "hawaii"),
    "KOA": ("Kona (Big Island)", "hawaii", "hawaii"),
    "ITO": ("Hilo (Big Island)", "hawaii", "hawaii"),
    "LIH": ("Lihue (Kauai)", "hawaii", "hawaii"),
    "SJO": ("San José", "costa_rica", "central_america"), "LIR": ("Liberia", "costa_rica", "central_america"),
    "GUA": ("Guatemala City", "guatemala", "central_america"), "PTY": ("Panama City", "panama", "central_america"),
    "SAL": ("San Salvador", "el_salvador", "central_america"),
    "MEX": ("Mexico City", "mexico_central", "mexico"), "OAX": ("Oaxaca", "mexico_central", "mexico"),
    "CUN": ("Cancún", "mexico_yucatan", "mexico"), "PVR": ("Puerto Vallarta", "mexico_pacific", "mexico"),
    "SJD": ("Los Cabos", "mexico_pacific", "mexico"),
    # South America
    "BOG": ("Bogotá", "colombia", "south_america"), "MDE": ("Medellín", "colombia", "south_america"),
    "CTG": ("Cartagena", "colombia", "south_america"),
    "LIM": ("Lima", "peru", "south_america"), "CUZ": ("Cusco", "peru", "south_america"),
    "UIO": ("Quito", "ecuador", "south_america"), "SCL": ("Santiago", "chile", "south_america"),
    "EZE": ("Buenos Aires", "argentina", "south_america"), "GRU": ("São Paulo", "brazil", "south_america"),
    "GIG": ("Rio de Janeiro", "brazil", "south_america"),
    # Europe
    "LIS": ("Lisbon", "portugal", "europe"), "BCN": ("Barcelona", "spain", "europe"),
    "MAD": ("Madrid", "spain", "europe"), "ATH": ("Athens", "greece", "europe"),
    "FCO": ("Rome", "italy", "europe"), "CDG": ("Paris", "france", "europe"),
    "AMS": ("Amsterdam", "netherlands", "europe"), "LHR": ("London", "uk", "europe"),
    "KEF": ("Reykjavík", "iceland", "europe"),
}

# City codes that expand to several airports.
METROS = {"TYO": ["NRT", "HND"], "OSA": ["KIX"], "BJS": ["PEK"], "LON": ["LHR"]}
METRO_NAMES = {"TYO": "Tokyo", "OSA": "Osaka"}


def expand(codes):
    out = []
    for c in codes:
        out.extend(METROS.get(c, [c]))
    return out


def city(code):
    if code in METRO_NAMES:
        return METRO_NAMES[code]
    return AIRPORTS.get(code, (code, "", ""))[0]


def country(code):
    code = METROS.get(code, [code])[0]
    return AIRPORTS.get(code, ("", "unknown", ""))[1]


def region(code):
    code = METROS.get(code, [code])[0]
    return AIRPORTS.get(code, ("", "", "unknown"))[2]


REGION_NAMES = {
    "taiwan": "Taiwan", "japan": "Japan", "seasia": "Southeast Asia",
    "nicaragua": "Nicaragua", "central_america": "Central America",
    "mexico": "Mexico", "south_america": "South America", "europe": "Europe",
    "hawaii": "Hawaii",
    "home": "US / Canada",
}

# ---------------------------------------------------------------------------
# Seasons: per country, a 12-character string for Jan..Dec.
#   G = good time to go, O = ok / shoulder, P = poor (rain, typhoons, heat, smoke)
# plus a short note shown in the dashboard.
# ---------------------------------------------------------------------------
SEASONS = {
    #                    JFMAMJJASOND
    "hawaii":          ("GGGGGGGGGGGG", "Good all year. Dec-Apr: whale season, big North Shore surf, more rain on windward sides; holidays are the priciest weeks."),
    "taiwan":          ("OOGGOPPPPGGG", "Best Oct-Apr. Summer is hot with typhoons (Jul-Sep)."),
    "japan":           ("OOGGGPPPOGGO", "Spring (cherry blossoms late Mar-early Apr, pricey) and fall foliage (Oct-Nov). Rainy June, hot humid summer."),
    "hongkong":        ("GGGOOPPPPGGG", "Oct-Mar is dry and mild; summer typhoons."),
    "thailand":        ("GGOPPOOOPOGG", "Nov-Feb is cool and dry. Mar-May very hot. Gulf islands (Koh Samui) good Jul-Aug."),
    "thailand_north":  ("GGPPPOOOOOGG", "Avoid Feb/Mar-Apr: crop-burning smoke makes air quality very bad."),
    "vietnam_south":   ("GGGGOPPPPOOG", "Dry Dec-Apr; rainy season May-Oct."),
    "vietnam_north":   ("OOGGOPPPOGGO", "Mar-Apr and Oct-Nov are ideal. Summer hot and wet."),
    "vietnam_central": ("OGGGGGGOPPPP", "Dry Feb-Aug; heavy rain and floods Sep-Dec."),
    "cambodia":        ("GGGOPPPPPOGG", "Nov-Mar dry and cooler. Apr hottest."),
    "philippines":     ("GGGGOPPPPPOG", "Dry Dec-May; typhoons Jun-Nov."),
    "bali":            ("PPPOGGGGGOPP", "Dry season Apr/May-Sep: great for summer and early fall."),
    "singapore":       ("OGGGOGGGOOPP", "Warm all year. Wettest Nov-Jan."),
    "malaysia":        ("OGGGOGGGOOPP", "West coast good most of the year; Nov-Jan wettest."),
    "nicaragua":       ("GGGGOPOPPPOG", "Dry season Dec-Apr is best. Rainy May-Nov (July often has a dry spell)."),
    "costa_rica":      ("GGGGOPOPPPOG", "Dry Dec-Apr on the Pacific side. Caribbean side is best Sep-Oct."),
    "guatemala":       ("GGGGOPPPPOGG", "Dry Nov-Apr. Rainy afternoons May-Oct."),
    "panama":          ("GGGOPPPPPPOG", "Dry Jan-Apr."),
    "el_salvador":     ("GGGGOPPPPOGG", "Dry Nov-Apr. Surf season Mar-Oct."),
    "mexico_central":  ("GGGGOOOOOGGG", "Highlands (CDMX, Oaxaca) are pleasant most of the year; Day of the Dead late Oct-early Nov."),
    "mexico_yucatan":  ("GGGGOPPPPOGG", "Dec-Apr is best. Hurricane season Jun-Nov; Sargassum seaweed spring/summer."),
    "mexico_pacific":  ("GGGGOPPPPOGG", "Nov-Apr. Very hot and humid in summer."),
    "colombia":        ("GGGOOOGGOOOG", "Dec-Mar and Jul-Aug are driest. Medellín is mild all year."),
    "peru":            ("PPOOGGGGGOOP", "Andes/Machu Picchu best May-Sep (dry). Inca Trail closed in Feb."),
    "ecuador":         ("OOOOGGGGGOOG", "Andes driest Jun-Sep. Galápagos good all year."),
    "chile":           ("GGGOPPPPOGGG", "Patagonia Nov-Mar. Santiago spring/fall nice."),
    "argentina":       ("GGGGOPPPOGGG", "Buenos Aires best spring/fall (Mar-May, Sep-Nov). Patagonia Nov-Mar."),
    "brazil":          ("GGGOOOOOOOGG", "Rio best Dec-Mar (hot, Carnival Feb/Mar)."),
    "portugal":        ("PPOOGGOOGGOP", "May-Jun and Sep-Oct are ideal; Jul-Aug crowded and hot."),
    "spain":           ("PPOGGGOOGGOP", "Spring and fall are ideal."),
    "greece":          ("PPPOGGOOGGPP", "May-Jun and Sep-Oct. Islands quiet in winter."),
    "italy":           ("PPOGGGOOGGOP", "Apr-Jun and Sep-Oct."),
    "france":          ("PPOGGGOOGGOP", "Spring and early fall."),
    "netherlands":     ("PPOGGGGGGOPP", "Apr (tulips) to Sep."),
    "uk":              ("PPOOGGGGGOPP", "May-Sep."),
    "iceland":         ("OOOOOGGGGOOO", "Summer for hiking; winter for northern lights."),
}


COUNTRY_NAMES = {
    "hongkong": "Hong Kong", "thailand_north": "Northern Thailand", "vietnam_south": "Southern Vietnam",
    "vietnam_north": "Northern Vietnam", "vietnam_central": "Central Vietnam", "bali": "Bali (Indonesia)",
    "costa_rica": "Costa Rica", "el_salvador": "El Salvador", "mexico_central": "Central Mexico",
    "mexico_yucatan": "Yucatán (Mexico)", "mexico_pacific": "Pacific Mexico", "uk": "UK",
}


def season(code, month):
    """Return ('G'|'O'|'P', note) for an airport and month (1-12)."""
    s = SEASONS.get(country(code))
    if not s:
        return "O", ""
    return s[0][month - 1], s[1]


SEASON_FACTOR = {"G": 1.0, "O": 0.82, "P": 0.55}
SEASON_LABEL = {"G": "Good season", "O": "Shoulder season", "P": "Off season"}

# ---------------------------------------------------------------------------
# Typical one-way cash fares from the US West Coast, USD.
# Used when the live API doesn't give a typical range, and for the sample data.
# Round trips are ~1.8x one way.
# ---------------------------------------------------------------------------
TYPICAL_ONEWAY = {
    #                  economy, premium, business
    "hawaii":          (260, 450, 750),
    "japan":           (620, 1300, 3600),
    "taiwan":          (680, 1400, 3900),
    "seasia":          (780, 1600, 4300),
    "nicaragua":       (380, 760, 1400),
    "central_america": (360, 720, 1300),
    "mexico":          (260, 520, 950),
    "south_america":   (560, 1150, 2600),
    "europe":          (560, 1250, 3300),
    "home":            (550, 1100, 3000),  # Asia -> US one way
}
CABIN_INDEX = {"economy": 0, "premium": 1, "business": 2}

# Short hops inside Asia (economy, one way)
TYPICAL_INTRA_ASIA = 140


def typical_price(origin, destination, cabin, trip="oneway"):
    o, d = region(origin), region(destination)
    if o not in ("home",) and d not in ("home",):
        base = TYPICAL_INTRA_ASIA * (1, 2.2, 4)[CABIN_INDEX[cabin]]
    else:
        far = d if d != "home" else o
        base = TYPICAL_ONEWAY.get(far, TYPICAL_ONEWAY["home"])[CABIN_INDEX[cabin]]
    return base * (1.8 if trip == "roundtrip" else 1.0)


# ---------------------------------------------------------------------------
# Points programs. seats.aero "source" name -> display name + which of your
# balances can fund it (with transfer ratio).
# ---------------------------------------------------------------------------
PROGRAMS = {
    "aeroplan":       ("Air Canada Aeroplan", {"amex": 1.0, "chase": 1.0}),
    "flyingblue":     ("Air France/KLM Flying Blue", {"amex": 1.0, "chase": 1.0}),
    "virginatlantic": ("Virgin Atlantic Flying Club", {"amex": 1.0, "chase": 1.0}),
    "united":         ("United MileagePlus", {"chase": 1.0}),
    "lifemiles":      ("Avianca LifeMiles", {"amex": 1.0}),
    "delta":          ("Delta SkyMiles", {"amex": 1.0}),
    "singapore":      ("Singapore KrisFlyer", {"amex": 1.0, "chase": 1.0}),
    "emirates":       ("Emirates Skywards", {"amex": 1.0, "chase": 1.0}),
    "etihad":         ("Etihad Guest", {"amex": 1.0}),
    "qantas":         ("Qantas Frequent Flyer", {"amex": 1.0}),
    "jetblue":        ("JetBlue TrueBlue", {"amex": 0.8, "chase": 1.0}),
    "british":        ("British Airways Avios", {"amex": 1.0, "chase": 1.0}),
    "iberia":         ("Iberia Avios", {"amex": 1.0, "chase": 1.0}),
    "aerlingus":      ("Aer Lingus Avios", {"amex": 1.0, "chase": 1.0}),
    "cathay":         ("Cathay Pacific Asia Miles", {"amex": 1.0}),
    "ana":            ("ANA Mileage Club", {"amex": 1.0}),
    "alaska":         ("Alaska / Atmos Rewards", {"alaska": 1.0}),
    # Qatar Avios: move Amex/Chase points to British Airways Avios, then combine into Qatar 1:1
    "qatar":          ("Qatar Privilege Club (Avios)", {"amex": 1.0, "chase": 1.0}),
    "finnair":        ("Finnair Plus (Avios)", {"amex": 1.0, "chase": 1.0}),
    "eva":            ("EVA Infinity MileageLands", {}),
    "jal":            ("JAL Mileage Bank", {}),
    "korean":         ("Korean Air SKYPASS", {}),
    "american":       ("American AAdvantage", {}),
    "smiles":         ("GOL Smiles", {}),
    "connectmiles":   ("Copa ConnectMiles", {}),
    "aeromexico":     ("Aeromexico Club Premier", {"amex": 1.6}),
    "turkish":        ("Turkish Miles&Smiles", {}),
    "velocity":       ("Virgin Australia Velocity", {}),
    "eurobonus":      ("SAS EuroBonus", {}),
}


def program_name(source):
    return PROGRAMS.get(source, (source.title(), {}))[0]


def points_available(source, balances):
    """Max points you could put into a program, pooling every card that transfers."""
    _, sources = PROGRAMS.get(source, ("", {}))
    return int(sum(balances.get(k, 0) * ratio for k, ratio in sources.items()))


VIA = {"qatar": "British Airways Avios", "finnair": "British Airways Avios"}


def funding(source):
    _, sources = PROGRAMS.get(source, ("", {}))
    names = [k.title() for k in sources] or ["(none of your cards)"]
    if source in VIA and sources:
        names[-1] += f" (via {VIA[source]})"
    return names


# Value of a point used as a yardstick: anything above this is a good redemption.
BENCHMARK_CPP = 1.4
