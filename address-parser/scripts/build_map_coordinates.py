#!/usr/bin/env python3
"""Build the coordinate files a map needs: postcodes, cities and country centres.

Usage:  python build_map_coordinates.py <output-dir>

Writes into <output-dir>:
  postcodes/<CC>.csv.gz   postcode,latitude,longitude,place,state   (GeoNames, India skipped)
  cities.csv.gz           country,name,asciiName,state,population,latitude,longitude   (GeoNames cities15000, India skipped)
  country_centres.csv     country,latitude,longitude   (Natural Earth label points)

Run by hand when the data needs refreshing; nothing runs this automatically.
Python standard library only. The output is byte-for-byte reproducible for the
same downloads. Sources and licences are listed in REFERENCE.md.
"""
import csv
import gzip
import io
import math
import shutil
import struct
import sys
import tempfile
import unicodedata
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

POSTCODES_URL = "https://download.geonames.org/export/zip/allCountries.zip"
CITIES_URL = "https://download.geonames.org/export/dump/cities15000.zip"
ADMIN1_URL = "https://download.geonames.org/export/dump/admin1CodesASCII.txt"
NATURAL_EARTH_URL = "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip"

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"
SKIPPED_COUNTRY = "IN"
POSTCODE_SKIPPED = {SKIPPED_COUNTRY, "AE"}  # IN uses India Post data; AE lists 10-digit building numbers, not postcodes
POSTCODE_PREFIX_LENGTH = {  # key by a code prefix: building-level codes (PT, JP, SG) or a CEDEX suffix (French territories)
    "PT": 4, "JP": 5, "SG": 3, "FR": 5, "GF": 5, "GP": 5, "MQ": 5, "RE": 5,
}
MILITARY_PLACES = ("APO", "FPO", "DPO")  # US military mail: the points are abroad, the addresses are not
TOWN_RADIUS_KM = 25  # a postcode row is "a town" only this close to a city of the same name
RETIRED_CODES = {"AN", "CS"}  # Netherlands Antilles, Serbia and Montenegro: still listed by GeoNames, no longer ISO codes
NOT_A_CITY = {"PPLX", "PPLH", "PPLQ", "PPLW"}  # city sections, historical, abandoned, destroyed

# Territories Natural Earth lacks, as (latitude, longitude).
EXTRA_CENTRES = {
    "BQ": (12.18, -68.25),
    "BV": (-54.42, 3.36),
    "CC": (-12.17, 96.83),
    "CX": (-10.49, 105.62),
    "GF": (3.93, -53.12),
    "GP": (16.25, -61.58),
    "MQ": (14.64, -61.02),
    "RE": (-21.12, 55.54),
    "SJ": (78.22, 15.65),
    "TK": (-9.20, -171.85),
    "YT": (-12.83, 45.17),
}


def download(url, folder):
    path = Path(folder) / url.rsplit("/", 1)[1]
    request = urllib.request.Request(url, headers={"User-Agent": "address-parser-map-build"})
    with urllib.request.urlopen(request, timeout=120) as response, open(path, "wb") as out:
        shutil.copyfileobj(response, out)
    return path


def valid_coordinate(lat_text, lon_text):
    try:
        lat, lon = float(lat_text), float(lon_text)
    except ValueError:
        return None
    if not (-90 < lat < 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):  # +-90 is a placeholder
        return None
    return lat, lon


def format_coordinate(value):
    return f"{value:.5f}"


def write_csv(path, header, rows, gzipped):
    """Write rows sorted, UTF-8, LF, reproducible (gzip without mtime or file name)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as raw:
        stream = gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) if gzipped else raw
        text = io.TextIOWrapper(stream, encoding="utf-8", newline="")
        writer = csv.writer(text, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(sorted(rows))
        text.close()


def read_postcode_rows(zip_path):
    """Stream allCountries.txt from the zip: {(country, postcode): [(lat, lon, place, state)]}."""
    groups = defaultdict(list)
    with zipfile.ZipFile(zip_path) as archive, archive.open("allCountries.txt") as raw:
        for line in io.TextIOWrapper(raw, encoding="utf-8"):
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 11 or cols[0] in POSTCODE_SKIPPED:
                continue
            postcode = cols[1].upper().replace(" ", "").replace("-", "")
            postcode = postcode[:POSTCODE_PREFIX_LENGTH.get(cols[0], len(postcode))]
            point = valid_coordinate(cols[9], cols[10])
            if cols[0] == "US" and cols[2].startswith(MILITARY_PLACES):
                continue
            if postcode and point:
                groups[(cols[0], postcode)].append((point[0], point[1], cols[2], cols[3]))
    return groups


def nearest_to_average(rows):
    avg_lat = sum(r[0] for r in rows) / len(rows)
    avg_lon = sum(r[1] for r in rows) / len(rows)
    return min(rows, key=lambda r: ((r[0] - avg_lat) ** 2 + (r[1] - avg_lon) ** 2, r[2]))


def plain(name):
    """Lower-case with accents removed, for comparing place names."""
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def distance_km(lat1, lon1, lat2, lon2):
    """Great-circle distance (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(a))


def town_population(row, cities):
    """Population of the largest city of the row's place name within TOWN_RADIUS_KM, or 0 if none."""
    nearby = [population for population, lat, lon in cities.get(plain(row[2]), [])
              if distance_km(row[0], row[1], lat, lon) <= TOWN_RADIUS_KM]
    return max(nearby, default=0)


def choose_row(rows, cities):
    """The most populated row lying at a city of its own name; otherwise the row nearest the average."""
    towns = [(town_population(r, cities), r) for r in rows]
    towns = [(population, r) for population, r in towns if population]
    if towns:
        return min(towns, key=lambda t: (-t[0], t[1][2]))[1]
    return nearest_to_average(rows)


def build_postcodes(zip_path, out_dir, cities_by_country):
    by_country = defaultdict(list)
    for (country, postcode), rows in read_postcode_rows(zip_path).items():
        lat, lon, place, state = choose_row(rows, cities_by_country.get(country, {}))
        by_country[country].append((postcode, format_coordinate(lat), format_coordinate(lon), place, state))
    for country, rows in by_country.items():
        write_csv(out_dir / "postcodes" / f"{country}.csv.gz",
                  ["postcode", "latitude", "longitude", "place", "state"], rows, gzipped=True)
    return len(by_country), sum(len(rows) for rows in by_country.values())


def read_state_names(admin1_path):
    names = {}
    for line in admin1_path.read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if len(cols) >= 2:
            names[cols[0]] = cols[1]
    return names


def build_cities(zip_path, admin1_path, out_dir):
    states = read_state_names(admin1_path)
    rows = []
    with zipfile.ZipFile(zip_path) as archive, archive.open("cities15000.txt") as raw:
        for line in io.TextIOWrapper(raw, encoding="utf-8"):
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 15 or cols[8] == SKIPPED_COUNTRY or cols[7] in NOT_A_CITY:
                continue
            point = valid_coordinate(cols[4], cols[5])
            if not point:
                continue
            state = states.get(f"{cols[8]}.{cols[10]}", "")
            rows.append((cols[8], cols[1], cols[2], state, int(cols[14] or 0),
                         format_coordinate(point[0]), format_coordinate(point[1])))
    write_csv(out_dir / "cities.csv.gz",
              ["country", "name", "asciiName", "state", "population", "latitude", "longitude"],
              rows, gzipped=True)
    return rows


def index_cities(city_rows):
    """{country: {plain name: [(population, lat, lon)]}} from the name and asciiName columns."""
    result = defaultdict(lambda: defaultdict(list))
    for country, name, ascii_name, _state, population, lat, lon in city_rows:
        for label in {plain(name), plain(ascii_name)}:
            result[country][label].append((population, float(lat), float(lon)))
    return result


def read_dbf(data):
    """Minimal dBase reader: yields one {field name: text} dict per record."""
    record_count, header_len, record_len = struct.unpack("<IHH", data[4:12])
    fields, pos = [], 32
    while data[pos] != 0x0D:
        name = data[pos:pos + 11].split(b"\0")[0].decode("ascii")
        fields.append((name, data[pos + 16]))
        pos += 32
    for i in range(record_count):
        start = header_len + i * record_len
        if data[start] == 0x2A:  # deleted record
            continue
        offset, record = start + 1, {}
        for name, length in fields:
            record[name] = data[offset:offset + length].decode("utf-8", "replace").strip("\0 ")
            offset += length
        yield record


def read_natural_earth_centres(zip_path):
    with zipfile.ZipFile(zip_path) as archive:
        dbf_name = next(n for n in archive.namelist() if n.endswith(".dbf"))
        data = archive.read(dbf_name)
    centres = {}
    for record in read_dbf(data):
        point = valid_coordinate(record["LABEL_Y"], record["LABEL_X"])
        code = record["ISO_A2_EH"]
        if point and len(code) == 2 and code != "-99":
            centres.setdefault(code, point)  # first record is the main country; later ones are its outlying areas
    return centres


def country_codes_needed():
    codes = set()
    for line in (KNOWLEDGE_DIR / "geonames_country_info.txt").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            codes.add(line.split("\t")[0])
    codes -= RETIRED_CODES
    return codes


def build_country_centres(zip_path, out_dir):
    centres = {**EXTRA_CENTRES, **read_natural_earth_centres(zip_path)}
    missing = sorted(country_codes_needed() - set(centres))
    if missing:
        sys.exit(f"No centre for country codes: {', '.join(missing)}")
    rows = [(code, format_coordinate(lat), format_coordinate(lon))
            for code, (lat, lon) in centres.items() if code in country_codes_needed()]
    write_csv(out_dir / "country_centres.csv", ["country", "latitude", "longitude"], rows, gzipped=False)
    return len(rows)


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python build_map_coordinates.py <output-dir>")
    out_dir = Path(sys.argv[1])
    if out_dir.exists() and any(out_dir.iterdir()):
        sys.exit(f"Output folder {out_dir} is not empty; use a new or empty folder.")
    with tempfile.TemporaryDirectory() as tmp:
        postcodes_zip = download(POSTCODES_URL, tmp)
        cities_zip = download(CITIES_URL, tmp)
        admin1 = download(ADMIN1_URL, tmp)
        natural_earth_zip = download(NATURAL_EARTH_URL, tmp)
        downloaded = date.today().isoformat()
        centres = build_country_centres(natural_earth_zip, out_dir)  # first: it can fail, and should leave nothing behind
        city_rows = build_cities(cities_zip, admin1, out_dir)
        countries, postcodes = build_postcodes(postcodes_zip, out_dir, index_cities(city_rows))
        cities = len(city_rows)
    print(f"postcodes: {postcodes} rows in {countries} country files")
    print(f"cities: {cities} rows")
    print(f"country centres: {centres} rows")
    print(f"downloaded: {downloaded}")


if __name__ == "__main__":
    main()
