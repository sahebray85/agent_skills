# address-parser: algorithm and knowledge-base reference

## Signal model

Every parse combines up to three independent signals, computed in `AddressParser`:

- **Phone dial-code** (`dial_isos_from_phone`): the phone's leading digits,
  matched against every country's dial code from `geonames_country_info.txt`
  (longest-prefix-first). A bare `+1` maps to `["US", "CA"]` specifically --
  NANP has ~20 member territories sharing `+1`, and without a real area-code
  table there's no way to pick further; US/CA are the dominant real-world
  case for this pair.
- **Country-name keyword** (`named_countries`): a country's name or alias
  (`NAME_ALIASES`) in the text, for every country, including those without
  postcodes. Accents are ignored and longer names match first, so "New Jersey"
  isn't Jersey and "Northern Ireland" isn't Ireland. A name counts only where an
  address would put one: before punctuation, a line end or a code. "12 Mali
  Street" doesn't name Mali. Short names (`UK`, `US`, `UAE`) are case-sensitive.
- **Format shape**: whether the extracted candidate's shape (digits only,
  vs. containing letters) matches a real, known postal-code pattern for a
  candidate country, AND the extracted value exists as a real key in
  `knowledge/global_postal_code_map.csv` (or the India/Mauritius overrides).

## The rules

Fix a wrong result by finding the rule that let it through, not by adding a case
for its country. Every rule below replaced several such cases.

1. **A code must be a real key** in the postcode map for its country.
2. **A code must stand alone**, not sit inside a longer number or word.
   Otherwise a phone number `425-0100` contains Polish `25-010`, and Indian
   `700001` contains a US ZIP.
3. **A code without letters needs another signal**: a phone number or a name
   pointing at its country. A 4 to 6 digit number is a valid code somewhere, or
   a house number. Letters (`SW1A 2AA`) are evidence enough.
4. **India is the default** (`IN: self_gating` in `config.yaml`). A 6-digit code
   in India's directory is Indian unless something points at another country. A
   foreign phone alone doesn't rule India out, because customers in India do have
   them, but it wins if its own country has that code too. Known cost: 2-4% of
   Romanian, Russian and Singaporean codes are also Indian, so with neither
   country nor phone they read as Indian.
5. **The last country named is the address's country.** A match from any other
   country is dropped, also when the named country has no postcodes (Qatar) or
   follows a `Country:` label and isn't recognised. "Jamaica, NY 11432, USA" is
   in the US. Two names don't conflict: a territory's parent (`TERRITORY_OF`:
   Jersey and UK, Guadeloupe and France), and a state that shares a country's
   name (Georgia).

Whether a country's format counts as digits is tested, not read from GeoNames'
format string: Argentina's `@####@@@` looks lettered, but its letters are
optional.

## Per-country code handling

GeoNames' regex and its postcode list don't always agree, so `core.py` adjusts
these before the map lookup:

- **GG, IM, JE:** use GB's regex, because GeoNames' own can't match `JE2 3AB`.
  The outward code must match exactly.
- **BM, EC, HN, MU and others** whose regex is missing or doesn't fit their own
  codes: the shapes of the map's keys are used instead (`_pattern_from_keys`).
- **US:** `10118-0110` is looked up as `10118`.
- **AR:** `X5000ABC` is looked up as `5000`.
- **LV:** `1001` is looked up as `LV-1001`.
- **FR, GF, GP, MQ, RE:** a CEDEX code (`75380 Paris CEDEX 08`) counts only when
  the word CEDEX follows it, and returns the 5 digits.
- **BR:** GeoNames lists general codes only. A street-level code (`01310-100`)
  takes its state from the known codes on either side, if both belong to one
  state and the phone or text points at Brazil. The code itself is not proven to
  exist, so it scores lower, with the reason `state from code range`.

## Known limitations (found during this skill's own validation, not fixed)

- **Extraction only sees the strict, official GeoNames regex.** Real
  addresses sometimes insert stray whitespace mid-code (a Canadian postcode
  typed as `K2 J0 N 6` instead of `K2J 0N6`). The official regex tolerates
  at most one optional space in the right place, so this specific shape of
  messiness isn't extracted. `candidates_for()` recovers the analogous
  no-space case (`D15X4Y0` for Ireland) via prefix variants, but doesn't
  attempt a fully whitespace-tolerant re-scan. Trade-off accepted in favor
  of using the authoritative per-country regex for the other ~120
  countries rather than hand-tuning one more.
- **Some valid codes return blank:**
  - Argentine codes 1000-1499 (Buenos Aires city): missing from GeoNames.
  - Brazilian street-level codes where the known codes on either side belong
    to different states.
  - An Indian PIN written with a space (`700 001`).
- **Some places have no state**, so `state` is blank for a correct match: SG, GG,
  IM, JE, ZA, RS, SI and others GeoNames gives none for.
- **A historical pincode/state/countryCode value isn't always re-derivable
  from address1 alone.** If a downstream pipeline lets a human hand-correct
  a lookup column directly (bypassing the source address text) — the
  Sharanaya Boutique project's own workflow did exactly this — a fresh
  reparse of address1 can legitimately return blank even though the
  original file has a value, because the evidence for that value was never
  in address1 to begin with. This isn't a bug to chase; enrich_csv.py's
  fill-only-when-blank rule means it's harmless (an already-filled value is
  never touched).

## Output schema (`AddressParser.parse()`)

```json
{
  "postalCode": "B20",
  "countryCode": "GB",
  "state": "England",
  "confidence": 75,
  "reasons": ["map-validated", "keyword-corroborated", "self-gating format"],
  "diagnostics": {"phone_isos": ["IN"], "keyword_isos": ["GB"]}
}
```
All fields blank/zero/empty when nothing could be safely determined --
never a guess. `confidence` is a relative ranking score (see
`config.yaml`'s `confidence_points`), not a probability.

## Knowledge files

| File | Source | Schema |
|---|---|---|
| `geonames_country_info.txt` | GeoNames countryInfo.txt | tab-separated, see file's own `#` header row |
| `global_postal_code_map.csv` | GeoNames allCountries.zip, deduped | `countryCode,postalCode,state` |
| `india_pincode_state_map.csv` | India Post directory, majority-voted | `pincode,state,countryCode` |
| `india_post_directory_source.csv` | India Post (raw, for regeneration) | `circlename,regionname,...,pincode,...,statename,...` |
| `mauritius_post_office_codes.csv` | user-supplied | `Locality,Sub_locality,Street,Code` |

See `scripts/refresh_knowledge.py` for how the first two are regenerated.

## Map coordinates

Built by `python scripts/build_map_coordinates.py <output-dir>`. Run by hand;
nothing calls it automatically. The output folder must be new or empty (the
script exits before downloading otherwise, so old files never mix in). All CSVs are UTF-8, comma separated, LF line
ends, with a header row and sorted rows. The `.gz` files carry no timestamp or
file name, so the same downloads always give the same bytes. Coordinates are
decimal degrees with 5 decimals.

| Output | Columns |
|---|---|
| `postcodes/<CC>.csv.gz` | `postcode,latitude,longitude,place,state` |
| `cities.csv.gz` | `country,name,asciiName,state,population,latitude,longitude` |
| `country_centres.csv` | `country,latitude,longitude` |

### Sources

- Postcodes: GeoNames `export/zip/allCountries.zip`, streamed from the zip.
- Cities: GeoNames `export/dump/cities15000.zip`; state names from
  `export/dump/admin1CodesASCII.txt` (blank when the code has no entry).
- Country centres: Natural Earth `ne_10m_admin_0_countries.zip`, the label
  point (`LABEL_Y`, `LABEL_X`) of the `ISO_A2_EH` code (`ISO_A2` is -99 for
  France and Norway). Where several features share a code (for example France
  and Clipperton Island) the first, main-country feature wins.

### Rules

- India (`IN`) is skipped in postcodes and cities; use the India Post data.
- Postcodes are upper-cased with spaces and hyphens removed. Rows with a blank,
  out-of-range or 0/0 coordinate are dropped, and so are rows with a latitude
  of exactly 90 or -90 (placeholder points). A blank state is kept.
- US rows whose place starts with APO, FPO or DPO (military mail) are dropped:
  their points are abroad.
- Several rows for one postcode: a row counts as a town only if it lies within
  25 km (`TOWN_RADIUS_KM`) of a city of the same name in that country (ignoring
  case and accents, against the name or asciiName). The town row whose nearby
  city is most populated is kept (tie: lowest place name). With no town row,
  the coordinates are averaged and the real row nearest that average is kept
  (tie: lowest place name).
- AE is skipped: its 178,172 codes are 10-digit building numbers, not
  postcodes. (`POSTCODE_SKIPPED` in the script.)
- Some countries are keyed by a prefix of the code (`POSTCODE_PREFIX_LENGTH`),
  and rows are grouped by that prefix before the rule above picks one. PT
  (first 4 characters), JP (5) and SG (3) list building-level codes, too many
  rows to load comfortably. FR, GF, GP, MQ and RE (5) carry a CEDEX suffix.

### Key formats

The `postcode` column is the key as the files give it, not always the full
code:

- GB, GG, JE and IM: outward code only (`SW1A`, `CF64`, `GY1`, `JE2`, `IM1`).
  CA and IE: first 3 characters (`H3H`, `A41`).
- NL and AR: 4 digits. MT: 3 letters. PT, JP, SG, FR and the French
  territories: the prefixes above.
- LU, LV, AZ, MD, HT and AD: the letter prefix is part of the key (`L1111`,
  `LV1001`, `AZ0100`, `MD2000`, `HT1110`, `AD100`).
- BR and CL: general codes only (8 and 7 digits).

- Cities drop feature codes PPLX (city sections), PPLH (historical), PPLQ
  (abandoned) and PPLW (destroyed).
- `country_centres.csv` holds every current ISO code in
  `knowledge/geonames_country_info.txt` (the retired `AN` and `CS` are
  excluded; `XK` is included). Territories Natural Earth lacks (BQ, BV, CC, CX,
  GF, GP, MQ, RE, SJ, TK, YT) come from a small constant table in the script.
  The script fails and lists the codes if any has no centre.
- Two centres are not the middle of the country: KI is Kiritimati
  (Christmas Island, in the Line Islands) and UM is Wake Island.

### Looking a place up

Try each step in order and stop at the first hit.

1. **Postcode.** Upper-case the input and remove spaces and hyphens. Try the
   whole code first, then its area key:

   | Country | Area key |
   |---|---|
   | GB, GG, JE, IM | drop the last 3 characters, if longer than 3 |
   | CA, IE, SG, MT | first 3 |
   | NL, PT | first 4 |
   | US, JP, FR, GF, GP, MQ, RE | first 5 |
   | all others | none: the whole code must match |

   Whole code first, because a short input (`CF64`) is already the key.
2. **City.** Fold case and accents, and match `name` or `asciiName`. If nothing
   matches, retry with `" city"` appended: some places exist only as
   `New York City` or `Al Ain City`.
   - A state was given: take the candidate in that state. If none is in it, take
     the only candidate, but with several go to step 3.
   - No state was given: take the most populated candidate.
3. **Country centre.** Mark the result approximate.

Inputs that miss step 1 and rely on the city:

- AR codes written in full (`X5000ABC`) and BR street-level codes (`01310-100`).
- LU, LV, AZ, MD, HT and AD codes written without their letters (`1111`).
- Any AE code, since AE has no postcode file.

States are full names in the files, so an abbreviation (`IL`) counts as a state
that doesn't match.

### Using these files to parse addresses

`scripts/core.py` doesn't read them. They could suggest a city from a postcode,
or a state from a city, but a map can tolerate more than a parser can:

- An area key proves that the area exists, not the full code: `CF64 9ZZ` passes
  because `CF64` does.
- Each postcode keeps one place even where several towns share it. Suggest it;
  keep what the customer wrote.
- With several cities of one name and no matching state, return blank. "Most
  populated" is a guess, fine for a dot on a map only.
- Build these files and `global_postal_code_map.csv` from the same GeoNames
  download. State names change between downloads (`Vlaanderen`, then `Flanders`).

### Licences

- GeoNames data is licensed
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): credit GeoNames
  (https://www.geonames.org) wherever the data is used.
- Natural Earth: its terms of use (https://www.naturalearthdata.com/about/terms-of-use/,
  read 2026-12-20) say the data is in the public domain, free to use in any
  manner including modification, with no permission needed. Crediting is
  unnecessary; "Made with Natural Earth." is offered if you want to cite it.
