# Flight deal finder

Searches cash fares (Google Flights via SerpApi) and award seats (seats.aero) for
your trip legs and a flexible-date explorer, scores every result, and writes a
dashboard to `output/dashboard.html`.

Runs on **sample data** until API keys are added. Sample prices are made up.

## Run it

```bash
python3 -m flightdeals                  # everything: trip legs + explorer
python3 -m flightdeals --legs asia_out  # just one leg (cheap; good for daily checks)
python3 -m flightdeals --explore-only   # just the "when should I go?" grid
python3 -m flightdeals --sample         # force sample data
python3 -m unittest discover tests      # tests
```

Python 3.11+ and nothing to install.

## Add API keys

1. Copy `.env.example` to `.env` and fill in:
   - `SERPAPI_API_KEY`: from serpapi.com. A full run uses about 260 searches;
     results are cached for 20 hours, so re-running the same day is free.
   - `SEATS_AERO_API_KEY`: from seats.aero, Pro plan → Settings → API.
2. Run again. The banner disappears once both keys work.

In a Claude Code cloud session, the seats.aero key is stored as a network secret that the
proxy adds to every request to seats.aero, so the code only needs a placeholder:
`SEATS_AERO_API_KEY=proxy python3 -m flightdeals`. The SerpApi key goes in the cloud
environment's variables as `SERPAPI_API_KEY`, because SerpApi takes the key in the URL
and the proxy can't add that.

## API limits and partial runs

- **Missing key:** if only one key is set, the part that needs the other is switched off
  (and the dashboard says so) instead of showing made-up prices. With no keys at all,
  everything runs on sample data as a demo.
- **SerpApi hourly limit:** the tool reads your plan's hourly limit and what's left this month
  from SerpApi's account endpoint, which doesn't use up a search. When the hour's limit is
  reached it stops, shows what's done, and tells you when to run again. Finished searches are
  cached for 20 hours, so the re-run picks up where it left off without paying twice.
  `--wait` makes it wait and continue on its own instead.
- **Order:** trip flights, then hotels, then the flexible-date explorer, so if the limit is hit
  it's the least urgent part that waits.
- **Suggested schedule on Starter ($25/mo, 1,000 searches):** trip flights and hotels weekly
  (`--no-explore`, ~170 searches), the explorer monthly (`--explore-only`, ~140).

## What it searches (edit `config.toml`)

The April trip: a week in Central America or Mexico, then Colombia → Ecuador → Peru, home from Lima.

| Leg | What | Dates |
|---|---|---|
| `whole_trip` | One cash multi-city ticket, economy: PDX → {Managua, Panama City, San José, San Salvador, Guatemala City, Mexico City} → {Bogotá, Medellín}, then Lima → PDX | Apr 7 / 13 / 28 |
| `to_central` | Business, one way, West Coast → those stopovers (cash and points) | Apr 5–8 |
| `to_managua` | Points connections into Managua (San Salvador, Panama City, Houston, Miami) | Apr 5–8 |
| `into_south` | Business, stopover city → Bogotá, Medellín, Cartagena, Quito, Lima | Apr 11–15 |
| `south_hops` | Cheap cash flights between Colombia, Ecuador and Peru | Apr 16–26 |
| `home` | Business, Lima / Cusco / Quito / Bogotá → West Coast (cash and points) | Apr 26–29 |
| explorer | Round trips to Latin America (and a couple of European cities), Mar–Nov 2027 | 14-day trips |

`trip = "multicity"` legs take a `pattern` of flights with `{stop}` / `{entry}` placeholders and
price every combination as a single Google Flights ticket.

## Separate searches (e.g. Hawaii)

Put another config in `configs/` and run it with `--config`. It gets its own dashboard
(`output/<name>.html`), alerts and history, so it never mixes with the main trip:

    SEATS_AERO_API_KEY=... python3 -m flightdeals --config configs/hawaii.toml --no-explore

`configs/hawaii.toml` compares the islands for New Year's (leave Dec 27-29, back Jan 2-3).
Round-trip legs can set `return_dates = [first, last]` to price every departure x return pair,
and `[report] plan = "alternatives"` makes the plan compare legs instead of adding them up.

## Seat types (business/first)

"Business" can mean very different seats on these routes, so every business or first
fare gets a seat type, shown as a tag on the dashboard and used in the score and plan:

| Seat | Meaning | Score factor |
|---|---|---|
| Lie-flat | a bed | x1.15 |
| Extra-recline seat | wide recliner with deep recline / leg rest (e.g. Aeromexico 737) | x1.0 |
| Recliner | domestic-first-style recliner (e.g. Alaska, United 737) | x0.95 |
| Economy-style seat | sold as business but only ~33" legroom (Avianca A320s) | x0.6, never chosen by the plan |

Where it comes from: Google Flights' label for each flight (cash searches); points
itineraries on the same flight numbers reuse that label, otherwise seats.aero's aircraft
type gives a guess (marked "guess"). Multi-flight trips are weighted by time on each
flight, so a recliner to Mexico City plus a lie-flat 787 to LA shows "part lie-flat".
`max_trip_lookups` in `[budget]` caps the seats.aero itinerary lookups this needs.

## Hotels tab

For each stay in `[hotels]` in `config.toml` (Granada, San Juan del Sur, Panama City, Medellín,
Quito, Cusco, Lima), it searches Google Hotels through the same SerpApi key: one
general search plus one each for Hyatt, Marriott, Hilton and IHG, so about 45 searches.

Every hotel lists each way to pay and the cents per point it gets you:
- cash
- Chase Travel / Amex Travel, at the rates set in config (`chase_portal_cpp`, `amex_portal_cpp`)
- transfers: Chase → Hyatt / Marriott / IHG 1:1, Amex → Hilton 1:2, Marriott / Choice 1:1

Award prices are **estimates**: Hyatt from its award chart (category guessed from the cash
rate), the others from their usual point value. Confirm on the chain's site before transferring.
The suggested plan uses the points left after the flight plan on the stays where they get the
most cents per point, and picks the best-value cash hotel everywhere else. The flight plan
spends Amex before Chase, because Chase is the only way to get Hyatt points.

`python3 -m flightdeals --hotels-only` searches only hotels.

## How the deal score works (0–100)

- **Value**: cash fare compared with Google's typical price, or for points, the cents per
  point you get (1.4¢ counts as a solid redemption).
- **x region preference** (`region_weights` in config: South America and Nicaragua 1.0,
  rest of Central America 0.95, Mexico 0.9, Europe 0.6).
- **x season** (good 1.0 / shoulder 0.82 / off season 0.55, from the season guide in `flightdeals/data.py`).
- **x stops**, plus the cost of getting to SEA/SFO/LAX/YVR when a flight starts there.
- Award seats your points can't cover are marked down heavily. Amex and Chase points are
  pooled for programs both transfer to (Aeroplan, Flying Blue, Virgin Atlantic…).

About 50 is a typical price in a good season for a region you like; 80+ is roughly twice
the usual value and gets flagged as a **Deal**.

## Alerts

Each run compares with the previous one and lists new deals (score ≥ `alert_score`) or
prices that dropped 10%+. They are printed and saved to `output/alerts.json`.

## Notes

- seats.aero shows saver space airlines have released. Always confirm on the airline's site
  before transferring points: transfers can't be undone.
- seats.aero reports award taxes in cents (checked against live results).
- Qatar Avios count as reachable: move Amex or Chase points to British Airways Avios, then
  combine them into Qatar Privilege Club 1:1.
