---
name: address-parser
description: Parses free-text addresses in any country/format to extract postal code, state/region, and ISO country code, using deterministic lookup against a GeoNames-derived global knowledge base plus India Post and Mauritius directories -- never guesses, returns blank when nothing is safely corroborated. Use when asked to extract, validate, or enrich a pincode/ZIP/postcode/state/country from address text or a CSV of address records, or to write Java code that does the same. Also use when building or looking up map coordinates for a postcode, city or country outside India.
---

# address-parser

Deterministic, explainable postal-code/state/country extraction. No LLM
guessing and no vector/semantic search -- every result is either a real
key in `knowledge/global_postal_code_map.csv` (or the India/Mauritius
overrides) or blank. The one exception is a Brazilian street-level code, whose
state comes from its code range. See [REFERENCE.md](REFERENCE.md) for the full
signal/safety model before changing any matching logic.

## Quick start

Single address:

```bash
python scripts/parse_address.py "91 Leopold Avenue, Birmingham, B20 1EX, UK" --phone +447393873459
```

Returns JSON: `postalCode`, `state`, `countryCode`, `confidence`, `reasons`,
and `diagnostics` (which signals fired). All fields come back blank rather
than a low-confidence guess when nothing is corroborated -- a blank field
reads as "needs review" downstream; a wrong one silently doesn't.

Batch CSV:

```bash
python scripts/enrich_csv.py customers.csv customers_enriched.csv \
    --address-col address1 --phone-col primaryPhone
```

Fill-only-when-blank: a row whose `pincode` column already has a value is
never touched, even if re-parsing today would produce something different.
Prints a structural validation block (row count, and a hard check that no
previously-present value was cleared or altered) every run.

## How matching works, briefly

1. Collect signals: the phone's dial code, and any country named in the text.
2. Find codes that stand alone in the text and are real keys for their country.
3. A code with letters is evidence enough. A code without needs a signal from
   step 1, except that a 6-digit Indian PIN is taken as Indian by default.
4. Drop a match if the last country named in the text is a different one.

Rules, reasons and costs: [REFERENCE.md](REFERENCE.md#the-rules).

`config.yaml` holds the tunable knobs (confidence scoring, per-country
overrides like India's or UAE's) -- edit that, not the matching logic in
`scripts/core.py`, to retune behavior. After changing `core.py`, run
`python -m unittest discover tests`. Add a wrong result to `tests/cases.csv`
first, then fix the rule behind it.

## Refreshing the knowledge base

Automatic, stale-while-revalidate: every `AddressParser()` construction
checks `knowledge/cache_meta.json`'s `downloaded_at` against
`config.yaml`'s `knowledge_cache.expiry_days` (60 by default). Past that,
it kicks off `refresh_knowledge.py` as a fully detached background
subprocess and immediately continues using the **existing** knowledge
files -- a refresh never blocks a parse or a batch run. The subprocess
downloads to temp files and atomically swaps them in, so a concurrent
read never sees a half-written file; only the *next* invocation, after
the swap, sees the fresh data. A lock file prevents piling up duplicate
downloads if several invocations happen while one is already running.

You normally never need to run anything by hand. To force an immediate
refresh anyway: `python scripts/refresh_knowledge.py`. Check
`knowledge/LAST_REFRESHED.txt` or `cache_meta.json` for when this last
happened, and `knowledge/refresh_last_run.log` for the most recent run's
output. See the script's own docstring for what it does and doesn't cover
(India Post and Mauritius data have no auto-refresh source).

## Writing Java

If asked for a Java implementation of any part of this (a validator, a
knowledge-file loader, a full port), see
[JAVA_REFERENCE.md](JAVA_REFERENCE.md) -- generate fresh from `core.py`
each time rather than reusing Java from an earlier conversation.

## Building map coordinates

`scripts/build_map_coordinates.py <output-dir>` builds the coordinate files a
map needs to place an address abroad: a latitude/longitude per postcode
(`postcodes/<CC>.csv.gz`, India excluded), per city (`cities.csv.gz`, places of
15,000+ people, plus capitals) and a centre point per country (`country_centres.csv`). It
downloads GeoNames and Natural Earth data into a temporary folder, cleans up
after itself, and writes identical bytes for identical downloads.

Run it by hand when the coordinates need refreshing. Nothing runs it
automatically (unlike `refresh_knowledge.py`), and the generated files are
not committed here. Columns, sources, rules and licences:
[REFERENCE.md](REFERENCE.md#map-coordinates).

Before writing code that reads these files, read
[Looking a place up](REFERENCE.md#looking-a-place-up): many postcodes are keyed
by area, so a full code misses unless it is shortened per country.
