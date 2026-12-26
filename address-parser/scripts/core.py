"""
Shared address-parsing core for the address-parser skill.

Given a free-text address (optionally paired with a phone number for extra
corroboration), returns the best-supported (postal_code, state, countryCode)
triple, or blanks if nothing can be safely determined.

SAFETY MODEL (read this before changing anything; REFERENCE.md has the why):

1. A code only counts if it is a real key in the postcode map for that
   country. One exception: Brazilian street-level codes, see brazil_state().
2. A code must stand alone in the text, not be part of a longer number or word.
3. A code without letters also needs a phone number or country name that
   points at its country. India is the default: see INDIA in REFERENCE.md.
4. The last country named in the text is the address's country. A match from
   any other country is dropped, even if we can't resolve the named one.

These are rules about codes in general. When an address comes out wrong, find
the rule that let it through rather than adding a case for its country, and
add the address to tests/cases.csv.

Format/classification data (which shape each country's postal code has, and
the regex to extract it) comes straight from GeoNames' own reference file
(knowledge/geonames_country_info.txt) -- the same source the postal lookup
map itself was built from, so the ISO-3166 codes always agree.

A country can have a perfectly good format/regex here and still never
resolve anything, if knowledge/global_postal_code_map.csv has zero rows for
it (no real postal-code data was ever found for that country in GeoNames'
export) -- Saudi Arabia is a concrete example: SA has a real format entry
("#####") but zero rows in the postal map, so it will never match until a
real Saudi source (like the Mauritius file) is supplied.
"""

import csv
import re
import sys
import unicodedata
from bisect import bisect
from collections import defaultdict
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

try:
    from cache_manager import maybe_trigger_background_refresh
except ImportError:
    def maybe_trigger_background_refresh(config):
        return False

SKILL_DIR = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = SKILL_DIR / "knowledge"
CONFIG_PATH = SKILL_DIR / "config.yaml"

COUNTRY_INFO_PATH = KNOWLEDGE_DIR / "geonames_country_info.txt"
GLOBAL_MAP_PATH = KNOWLEDGE_DIR / "global_postal_code_map.csv"
INDIA_MAP_PATH = KNOWLEDGE_DIR / "india_pincode_state_map.csv"
MAURITIUS_SOURCE_PATH = KNOWLEDGE_DIR / "mauritius_post_office_codes.csv"
PHONE_PREFIX_PATH = KNOWLEDGE_DIR / "phone_country_prefixes.csv"

# Country-name aliases real address text uses that GeoNames' own "Country"
# column doesn't (colloquial names, sub-nation names, old names). Extend
# this deliberately when a real address is found using one -- don't guess
# ahead of evidence, same discipline as the rest of this knowledge base.
NAME_ALIASES = {
    "us": "US", "u.s.": "US", "usa": "US", "u.s.a.": "US", "america": "US", "united states of america": "US",
    "uk": "GB", "u.k.": "GB", "britain": "GB", "great britain": "GB",
    "england": "GB", "scotland": "GB", "wales": "GB", "northern ireland": "GB",
    "eire": "IE", "republic of ireland": "IE",
    "uae": "AE", "u.a.e.": "AE", "dubai": "AE", "abu dhabi": "AE",
    "holland": "NL", "netherlands": "NL",
    "deutschland": "DE", "osterreich": "AT", "schweiz": "CH", "suisse": "CH", "svizzera": "CH",
    "belgique": "BE", "belgie": "BE", "espana": "ES", "italia": "IT", "polska": "PL",
    "sverige": "SE", "norge": "NO", "danmark": "DK", "suomi": "FI",
    "czech republic": "CZ", "macedonia": "MK", "turkey": "TR", "turkiye": "TR",
    "russia": "RU", "russian federation": "RU",
    "brasil": "BR",
    "india": "IN", "bharat": "IN",
    "burma": "MM", "vietnam": "VN", "viet nam": "VN", "korea": "KR", "south korea": "KR",
    "republic of korea": "KR", "north korea": "KP", "macau": "MO", "brunei darussalam": "BN",
    "east timor": "TL", "timor-leste": "TL",
    "palestine": "PS", "syrian arab republic": "SY",
    "ivory coast": "CI", "cote d'ivoire": "CI", "congo": "CG", "swaziland": "SZ", "cape verde": "CV",
    "holy see": "VA", "virgin islands (british)": "VG", "virgin islands (u.s.)": "VI",
    "bonaire": "BQ", "cocos (keeling) islands": "CC",
    # US places whose names contain a country's name.
    "new jersey": "US", "jersey city": "US", "new mexico": "US",
}

# Territories with their own ISO code whose addresses often name the parent
# country instead: that supports the match rather than contradicting it.
TERRITORY_OF = {
    **dict.fromkeys(("GG", "IM", "JE"), "GB"),
    **dict.fromkeys(("AS", "GU", "MP", "PR", "VI"), "US"),
    **dict.fromkeys(("BL", "GF", "GP", "MF", "MQ", "NC", "PF", "PM", "RE", "WF", "YT"), "FR"),
    **dict.fromkeys(("FO", "GL"), "DK"),
    "AX": "FI", "SJ": "NO",
}

# Short tokens (<=3 chars) are only trusted as a country signal when they
# appear in the text in this EXACT case -- "us"/"in" are common English
# words and would false-positive constantly if matched case-insensitively.
# Mirrors the case-sensitive US-state-abbreviation guard already proven
# necessary in phase2/enrich_pincode_global.py this session.
SHORT_TOKEN_MAXLEN = 3

# Crown dependencies use UK postcodes. GeoNames' own regex for them is too
# narrow (it can't match "JE2 3AB"), so they borrow GB's.
CROWN_DEPENDENCIES = {"GG", "IM", "JE"}

# What may follow a country name: punctuation, a line or text end, or a code.
NAME_ENDS = re.compile(r"[ \t]*(?:[^\w\s]|[\r\n]|$|[A-Z]{0,4}-?\d)")
COUNTRY_LABEL = re.compile(r"\bcountry\s*[:=-]\s*([^,;\n]*)", re.IGNORECASE)

CEDEX_SUFFIX = re.compile(r"\s+CEDEX\b.*", re.IGNORECASE)


def _clean_digits(s):
    return re.sub(r"\D", "", s or "")


def _fold(text):
    """Accents removed one character at a time, so positions don't move."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in text or "")


def _standalone(body):
    """A pattern that doesn't match inside a longer number or word. A letter
    may touch a leading digit: "Kolkata700001" is common, "9615 Ex|ample" is not."""
    return re.compile(r"(?<!\d)(?<!\d[-/])(?<![A-Za-z](?=[A-Za-z]))(?:" + body + r")"
                      r"(?!\d)(?![-/]\d)(?!(?<=[A-Za-z])[A-Za-z])", re.IGNORECASE)


def _pattern_from_keys(codes):
    """Regex for the shapes the map's own keys have, e.g. "CR 01" and "HS 02"."""
    shapes = {re.sub(r"[A-Z]", "@", re.sub(r"\d", "#", code)) for code in codes}
    return "|".join(re.escape(shape).replace(r"\#", r"\d").replace("@", "[A-Z]").replace(r"\ ", r"\s?")
                    for shape in sorted(shapes, key=len, reverse=True))


def load_config():
    defaults = {
        "require_corroboration_for_digit_formats": True,
        "knowledge_cache": {
            "expiry_days": 60,
            "auto_refresh": True,
        },
        "confidence_points": {
            "map_validated": 40,
            "phone_corroborated": 20,
            "keyword_corroborated": 20,
            "alpha_format_self_gated": 15,
            "state_from_code_range": 25,
            "contradiction_penalty": -100,
        },
        "country_overrides": {
            # Keep identical to config.yaml, which holds the reasons.
            # iso2 -> "always_require_corroboration" | "self_gating" | "never_attempt"
            # e.g. AE's postal data is synthetic Makani-style, not a real
            # postal system -- keep requiring corroboration even though a
            # future GeoNames refresh might otherwise reclassify it.
            "AE": "always_require_corroboration",
            "IN": "self_gating",
        },
    }
    if yaml is None or not CONFIG_PATH.exists():
        return defaults
    with open(CONFIG_PATH, encoding="utf-8") as f:
        loaded = yaml.safe_load(f) or {}
    defaults.update(loaded)
    return defaults


def load_country_info():
    """iso2 -> {name, dial, fmt, regex, is_digit_format, pattern}. Countries
    without a postcode format are kept: their names still have to be recognised."""
    countries = {}
    with open(COUNTRY_INFO_PATH, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 15:
                continue
            iso2, name, dial, fmt, regex = cols[0], cols[4], cols[12], cols[13], cols[14]
            pattern = None
            is_digit_format = True
            try:
                anchored = re.compile(regex.strip(), re.IGNORECASE)
                # Don't trust the '@' (letter placeholder) in the human
                # format string alone -- some countries' letter positions
                # are OPTIONAL in the real regex (Argentina's leading/
                # trailing letters are both `?`/`{0,3}`), so a pure-digit
                # string still satisfies them. Empirically test: if any
                # plausible all-digit length fully matches the ORIGINAL
                # anchored regex, this format can produce a bare-digit
                # match and must be treated as needing corroboration,
                # regardless of what the format string suggests.
                is_digit_format = any(anchored.fullmatch("1" * n) for n in range(3, 11))
                # Strip anchors for extraction: search anywhere in the
                # address text instead of requiring the whole string to be
                # just the postal code.
                body = regex.strip()
                body = re.sub(r"^\^", "", body)
                body = re.sub(r"\$$", "", body)
                pattern = _standalone(body) if body else None
            except re.error:
                pattern = None
            countries[iso2] = {
                "name": name, "dial": dial, "fmt": fmt, "regex": regex,
                "is_digit_format": is_digit_format, "pattern": pattern,
            }
    for iso2 in CROWN_DEPENDENCIES:
        countries[iso2]["pattern"] = countries["GB"]["pattern"]
    return countries


def build_name_to_iso2(country_info):
    mapping = {}
    for iso2, info in country_info.items():
        mapping[_fold(info["name"]).strip().lower()] = iso2
    for alias, iso2 in NAME_ALIASES.items():
        mapping[alias] = iso2
    # Longest first: named_countries() relies on this order.
    return dict(sorted(mapping.items(), key=lambda item: -len(item[0])))


def build_dialcode_to_iso2(country_info):
    """numeric dial-code string -> list of candidate iso2s, longest-prefix first."""
    by_code = defaultdict(list)
    for iso2, info in country_info.items():
        code = _clean_digits(info["dial"])
        if code:
            by_code[code].append(iso2)
    return by_code


def load_postal_map(country_info):
    """iso2 -> {postalCode: state}, then IN/MU overridden by dedicated sources."""
    gmap = defaultdict(dict)
    if GLOBAL_MAP_PATH.exists():
        with open(GLOBAL_MAP_PATH, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                iso2 = row["countryCode"]
                pc = row["postalCode"].strip('="')
                gmap[iso2][pc] = row["state"]

    # India: prefer the India Post directory-derived map -- more complete
    # and more accurate than GeoNames' own sparse IN rows.
    if INDIA_MAP_PATH.exists():
        gmap["IN"] = {}
        with open(INDIA_MAP_PATH, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                pc = row["pincode"].strip('="')
                gmap["IN"][pc] = row["state"]

    # Mauritius: GeoNames has zero usable rows for MU (confirmed this
    # session) -- entirely sourced from the user-supplied local file.
    if MAURITIUS_SOURCE_PATH.exists():
        counts = defaultdict(lambda: defaultdict(int))
        with open(MAURITIUS_SOURCE_PATH, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                code = (row.get("Code") or "").strip()
                locality = (row.get("Locality") or "").strip()
                if code and locality:
                    counts[code][locality] += 1
        gmap["MU"] = {code: max(loc_counts, key=loc_counts.get)
                      for code, loc_counts in counts.items()}
    return gmap


class AddressParser:
    def __init__(self):
        self.config = load_config()
        if maybe_trigger_background_refresh(self.config):
            print("address-parser: knowledge cache is stale, refreshing in the "
                  "background (this run still uses the current data)", file=sys.stderr)
        self.country_info = load_country_info()
        self.name_to_iso2 = build_name_to_iso2(self.country_info)
        self.dialcode_to_iso2 = build_dialcode_to_iso2(self.country_info)
        self.postal_map = load_postal_map(self.country_info)
        # GeoNames' regex doesn't fit its own codes for a few countries (BM, EC,
        # HN...), and some with codes have no regex (MU): use the keys' shapes.
        for iso2, codes in self.postal_map.items():
            info = self.country_info.get(iso2)
            sample = list(codes)[::max(1, len(codes) // 50)]
            if info and sample and not any(set(self.candidates_for(iso2, code + self._sample_ending(iso2))) & codes.keys()
                                           for code in sample):
                info["pattern"] = _standalone(_pattern_from_keys(codes))
        self.cedex_map = {iso2: {CEDEX_SUFFIX.sub("", code): state for code, state in codes.items()
                                 if CEDEX_SUFFIX.search(code)}
                          for iso2, codes in self.postal_map.items()}
        self._brazil_codes = sorted(self.postal_map.get("BR", {}))
        self._dial_codes_by_len = sorted(self.dialcode_to_iso2, key=len, reverse=True)

    # ---- signal detection -------------------------------------------------

    def dial_isos_from_phone(self, phone):
        digits = _clean_digits(phone).lstrip("0")
        if not digits:
            return []
        if digits.startswith("1"):
            return ["US", "CA"]  # NANP: dominant real-world case, not fully decodable without area codes
        for code in self._dial_codes_by_len:
            if digits.startswith(code) and code != "1":
                return list(self.dialcode_to_iso2[code])
        return []

    def named_countries(self, text):
        """iso2 -> position of its last mention. Longest name first, and each
        match is blanked out, so "New Jersey" isn't also read as Jersey. A
        name followed by another word doesn't count: "12 Mali Street"."""
        text = _fold(text)
        mentions = []
        for name, iso2 in self.name_to_iso2.items():
            short = len(name.replace(".", "")) <= SHORT_TOKEN_MAXLEN
            if name not in text.lower():
                continue
            pattern = re.compile(r"(?<!\w)" + re.escape(name.upper() if short else name) + r"(?!\w)",
                                 0 if short else re.IGNORECASE)  # short: case-sensitive on purpose
            mentions += [(match.start(), match.end(), iso2) for match in pattern.finditer(text)]
            text = pattern.sub(lambda match: "|" * len(match.group()), text)
        return {iso2: start for start, end, iso2 in sorted(mentions) if NAME_ENDS.match(text, end)}

    def keyword_isos_in(self, text):
        return set(self.named_countries(text))

    def names_unknown_country(self, text):
        """True for "Country: X" when X isn't a country we recognise."""
        label = COUNTRY_LABEL.search(text or "")
        return bool(label and label.group(1).strip() and not self._labelled_country(label.group(1)))

    def _labelled_country(self, value):
        value = _fold(value).strip(" .")
        return self.named_countries(value) or value.upper() in self.country_info

    # ---- candidate extraction ---------------------------------------------

    @staticmethod
    def _sample_ending(iso2):
        """What follows the area key in a full code, where the map holds only the area."""
        return {**dict.fromkeys(("GB", "GG", "IM", "JE"), " 1AA"), "CA": " 1A1", "IE": " A1A1",
                "NL": " AB", "MT": " 1234"}.get(iso2, "")

    def candidates_for(self, iso2, text):
        """Each match yields several key VARIANTS to try against the map,
        most-specific first: the full matched code as-is, with internal
        whitespace collapsed, with whitespace removed entirely, and just
        the first whitespace-separated token (the "outward code"/FSA
        convention some existing map data was built with, e.g. GB stores
        "B20" not "B20 1EX", CA stores "P7B" not "P7B 6J5"). Trying all
        variants means this works regardless of which granularity a given
        knowledge-map refresh happened to store."""
        info = self.country_info.get(iso2)
        if not info or not info["pattern"]:
            return []
        # Outer order: last-in-text match first (trailing zip/postcode
        # convention). Inner order, PER match: most-specific variant
        # first -- callers take the first validated hit, so within one
        # match a short accidental prefix (e.g. "B2") must never be
        # preferred over the fuller, correct code ("B20") just because
        # it also happens to validate against the map.
        out = []
        matches = list(info["pattern"].finditer(text or ""))
        for m in reversed(matches):
            raw = m.group(0).strip().upper()
            collapsed = re.sub(r"\s+", " ", raw)
            no_space = re.sub(r"\s+", "", raw)
            first_token = collapsed.split(" ")[0]
            variants = [collapsed, no_space, first_token]
            if iso2 in CROWN_DEPENDENCIES:
                variants = [no_space[:-3]]  # exactly the outward code: "GY96 4VV" is not GY9
            elif not info["is_digit_format"]:
                # Alphanumeric formats often have a short area/routing-key
                # PREFIX that's all our map has state-level data for (e.g.
                # Ireland's Eircode "D15X4Y0" -> map key "D15"), and real
                # addresses often omit the separating space entirely
                # ("D15X4Y0", not "D15 X4Y0"), so whitespace-splitting
                # alone can't find it. Longest prefix first -- most
                # specific still wins if multiple prefix lengths validate.
                # Only tried for letter-containing formats -- a short
                # numeric prefix risks colliding with an unrelated
                # country's own full-length numeric code.
                variants += [no_space[:4], no_space[:3], no_space[:2]]
            if re.fullmatch(r"\d{5}-\d{4}", raw):  # US ZIP+4: the map holds the 5-digit ZIP
                variants.append(raw[:5])
            if iso2 == "AR":  # "X5000ABC": the map holds the digits
                variants.append(_clean_digits(raw))
            if iso2 == "LV":  # GeoNames' regex leaves out the "LV-" the map key has
                variants.append("LV-" + _clean_digits(raw))
            for variant in variants:
                if variant and variant not in out:
                    out.append(variant)
        return out

    def lookup(self, iso2, code, text, corroborated):
        """(state, reason) for a code, or None when nothing supports it."""
        codes = self.postal_map.get(iso2, {})
        if code in codes:
            return codes[code], "map-validated"
        # A CEDEX code only counts when the text says CEDEX right after it:
        # "75380 Paris CEDEX 08".
        if (code in self.cedex_map.get(iso2, {})
                and re.search(re.escape(code) + r"\b\D*\bCEDEX\b", text, re.IGNORECASE)):
            return self.cedex_map[iso2][code], "map-validated"
        if iso2 == "BR" and corroborated:
            state = self.brazil_state(code)
            if state:
                return state, "state from code range"
        return None

    def brazil_state(self, code):
        """GeoNames lists only Brazil's general codes, but each state owns
        unbroken code ranges: when the known codes on both sides belong to
        one state, so does this code. Blank on a border between states."""
        if not re.fullmatch(r"\d{5}-\d{3}", code):
            return ""
        position = bisect(self._brazil_codes, code)
        neighbours = {self.postal_map["BR"][known]
                      for known in self._brazil_codes[max(position - 1, 0):position + 1]}
        return neighbours.pop() if len(neighbours) == 1 and 0 < position < len(self._brazil_codes) else ""

    def determine_country_candidates(self, phone, address1):
        phone_isos = set(self.dial_isos_from_phone(phone))
        keyword_isos = self.keyword_isos_in(address1)
        overrides = self.config.get("country_overrides", {})

        digit_isos_available = {iso for iso, info in self.country_info.items()
                                 if info["is_digit_format"]}
        alpha_isos_available = {iso for iso, info in self.country_info.items()
                                 if not info["is_digit_format"]}

        for iso, action in overrides.items():
            if action == "always_require_corroboration":
                alpha_isos_available.discard(iso)
                digit_isos_available.add(iso)
            elif action == "self_gating":
                digit_isos_available.discard(iso)
                alpha_isos_available.add(iso)
            elif action == "never_attempt":
                digit_isos_available.discard(iso)
                alpha_isos_available.discard(iso)

        signalled = phone_isos | keyword_isos
        digit_candidates = {iso for iso in digit_isos_available
                            if iso in signalled or TERRITORY_OF.get(iso) in signalled}

        # alpha formats only need to be present in our knowledge base to
        # attempt -- shape + map-validation is enough gating on its own.
        alpha_candidates = alpha_isos_available & set(self.postal_map)

        candidates = sorted(alpha_candidates | (digit_candidates & set(self.postal_map)))
        diagnostics = {
            "phone_isos": sorted(phone_isos),
            "keyword_isos": sorted(keyword_isos),
        }
        return candidates, diagnostics

    def check_contradiction(self, matched_iso2, state, address1):
        """True if the address is in a DIFFERENT country than the match: the
        last one named, as addresses end with their country."""
        if self.names_unknown_country(address1):
            return True
        named = self.named_countries(address1)
        if not named:
            return False
        last = max(named, key=named.get)
        return (last not in (matched_iso2, TERRITORY_OF.get(matched_iso2))
                # A state can share a country's name: "Atlanta, Georgia 30303".
                and last != self.name_to_iso2.get(_fold(state).lower()))

    # ---- top-level entry point ---------------------------------------------

    def parse(self, address1, phone=None):
        candidates, diag = self.determine_country_candidates(phone, address1 or "")
        points = self.config["confidence_points"]
        overrides = self.config.get("country_overrides", {})
        # Try independently-corroborated candidates (phone dial-code and/or
        # a country-name keyword actually found in the text) before
        # falling back to a self-gated-only alpha-format match. Without
        # this, an alphabetically-early self-gated country can coincidentally
        # validate against the map (e.g. "TA14" inside an email address
        # happens to be a real UK postcode) and win over the genuinely
        # corroborated country purely on alphabetical luck. A territory goes
        # before its parent: GeoNames also lists JE2 under GB.
        def corroboration_strength(iso2):
            return sum(iso2 in diag[signal] or TERRITORY_OF.get(iso2) in diag[signal]
                       for signal in ("phone_isos", "keyword_isos"))
        candidates = sorted(candidates, key=lambda iso2: (-corroboration_strength(iso2), iso2 not in TERRITORY_OF, iso2))
        for iso2 in candidates:
            for cand in self.candidates_for(iso2, address1):  # already ordered: last-in-text, most-specific first
                found = self.lookup(iso2, cand, address1 or "", corroboration_strength(iso2) > 0)
                if found:
                    state, evidence = found
                    if (not re.search("[A-Za-z]", cand) and not corroboration_strength(iso2)
                            and overrides.get(iso2) != "self_gating"):
                        continue  # digits alone: something else must point at the country
                    if self.check_contradiction(iso2, state, address1):
                        continue
                    score = points["map_validated" if evidence == "map-validated" else "state_from_code_range"]
                    reasons = [evidence]
                    if iso2 in diag["phone_isos"]:
                        score += points["phone_corroborated"]
                        reasons.append("phone-corroborated")
                    if iso2 in diag["keyword_isos"]:
                        score += points["keyword_corroborated"]
                        reasons.append("keyword-corroborated")
                    if not self.country_info[iso2]["is_digit_format"]:
                        score += points["alpha_format_self_gated"]
                        reasons.append("self-gating format")
                    return {
                        "postalCode": cand, "countryCode": iso2,
                        "state": state,
                        "confidence": score, "reasons": reasons,
                        "diagnostics": diag,
                    }
        return {
            "postalCode": "", "countryCode": "", "state": "",
            "confidence": 0, "reasons": ["no corroborated match"],
            "diagnostics": diag,
        }
