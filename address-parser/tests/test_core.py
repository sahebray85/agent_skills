"""Run from the skill folder: python -m unittest discover tests

cases.csv holds one made-up address per rule. Add to it rather than here.
"""
import csv
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import core  # noqa: E402

core.maybe_trigger_background_refresh = lambda config: False  # a test run must not start a download
CASES = Path(__file__).resolve().parent / "cases.csv"


class ParseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parser = core.AddressParser()

    def test_cases(self):
        with open(CASES, encoding="utf-8", newline="") as f:
            for case in csv.DictReader(f):
                with self.subTest(case["address"], why=case["why"]):
                    result = self.parser.parse(case["address"], case["phone"])
                    self.assertEqual({field: case[field] for field in ("postalCode", "countryCode", "state")},
                                     {field: result[field] for field in ("postalCode", "countryCode", "state")})

    def test_every_country_finds_its_own_codes_when_named(self):
        sample = random.Random(1)
        for iso2, codes in sorted(self.parser.postal_map.items()):
            plain = [code for code in codes if "CEDEX" not in code]
            for code in sample.sample(plain, min(5, len(plain))):
                address = f"Example St, Town {code}{core.AddressParser._sample_ending(iso2)}, " \
                          f"{self.parser.country_info[iso2]['name']}"
                with self.subTest(address):
                    result = self.parser.parse(address)
                    self.assertEqual((iso2, code), (result["countryCode"], result["postalCode"]))

    def test_numbers_that_are_not_postcodes_stay_blank(self):
        r = random.Random(2)
        shapes = ["Example St, call 555-01##", "Example St, call (###) 555-01##", "Example St, call 555 01##",
                  "Plot ###-##, Sector ##", "H.No ##-###, Road ##", "####-### Example St", "#### Example St",
                  "#### NE Example St", "##### Example St", "### ## Example St", "PO Box #####", "ref AB######"]
        for shape in shapes:
            for _ in range(40):
                address = "".join(str(r.randint(0, 9)) if c == "#" else c for c in shape) + ", Town"
                with self.subTest(address):
                    # Six digits may be Indian: that is the documented default.
                    self.assertIn(self.parser.parse(address)["countryCode"],
                                  ("", "IN") if "######" in shape else ("",))

    @unittest.skipIf(core.yaml is None, "PyYAML is not installed")
    def test_built_in_defaults_match_config_yaml(self):
        from_file = core.load_config()
        with mock.patch.object(core, "yaml", None):
            self.assertEqual(core.load_config(), from_file)


if __name__ == "__main__":
    unittest.main()
