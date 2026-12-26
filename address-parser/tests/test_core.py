"""Run from the skill folder: python -m unittest discover tests

All addresses are made up.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import core  # noqa: E402

core.maybe_trigger_background_refresh = lambda config: False  # a test run must not start a download


class ParseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parser = core.AddressParser()

    def check(self, cases):
        for address, *expected in cases:
            with self.subTest(address):
                result = self.parser.parse(address)
                self.assertEqual(expected, [result["postalCode"], result["countryCode"], result["state"]])

    def test_finds_the_code_country_and_state(self):
        self.check([
            ("1 High St, St Peter Port, Guernsey GY1 1AA", "GY1", "GG", ""),
            ("1 High St, Sark, Guernsey GY10 1AA", "GY10", "GG", ""),
            ("5 Bath St, St Helier, Jersey JE2 3AB", "JE2", "JE", ""),
            ("5 Bath St, St Helier, JE23AB", "JE2", "JE", ""),
            ("3 Main Rd, Douglas, Isle of Man IM1 1AA, UK", "IM1", "IM", ""),
            ("1 Example Pl, Singapore 048616", "048616", "SG", ""),
            ("1 Example Ave, New York, NY 10118-0110, USA", "10118", "US", "New York"),
            ("1 Rue X, 75380 Paris CEDEX 08, France", "75380", "FR", "Île-de-France"),
            ("1 Rue X, 75008 Paris, France", "75008", "FR", "Île-de-France"),
            ("Calle 1, X5000ABC Cordoba, Argentina", "5000", "AR", "Cordoba"),
            ("Calle 1, 5000 Cordoba, Argentina", "5000", "AR", "Cordoba"),
            ("Iela 1, Riga, LV-1001, Latvia", "LV-1001", "LV", "Riga"),
            ("Av Exemplo 1, Sao Paulo 01310-100, Brazil", "01310-100", "BR", "Sao Paulo"),
            ("Av Exemplo 1, Sao Paulo 01000-000, Brazil", "01000-000", "BR", "Sao Paulo"),
            ("Voorbeeld 1, 1012 AB Amsterdam, Netherlands", "1012", "NL", "North Holland"),
            ("1 Rue X, 97110 Pointe-a-Pitre, Guadeloupe", "97110", "GP", "Guadeloupe"),
            ("1 Rue X, 97400 Saint-Denis, Réunion", "97400", "RE", "Réunion"),
            ("1 Example Rd, Bengaluru 560001", "560001", "IN", "KARNATAKA"),
            ("1 Example St, Newark, New Jersey 07102, USA", "07102", "US", "New Jersey"),
            ("1 Example St, Newark, New Jersey 07102", "07102", "US", "New Jersey"),
            ("1 Example St, Jersey City, NJ 07302, USA", "07302", "US", "New Jersey"),
            ("1 Example St, Santa Fe, New Mexico 87501, USA", "87501", "US", "New Mexico"),
            ("1 Example St, Atlanta, Georgia 30303, USA", "30303", "US", "Georgia"),
            ("1 Example St, Belfast, Northern Ireland BT1 1AA", "BT1", "GB", "Northern Ireland"),
            ("10 Example St, London SW1A 2AA", "SW1A", "GB", "England"),
            ("1 Main St, Toronto M5V 2T6, Canada", "M5V", "CA", "Ontario"),
        ])

    def test_stays_blank_when_not_corroborated(self):
        self.check([(address, "", "", "") for address in (
            "Av Exemplo 1, 01310-100",                         # Brazilian shape, nothing says Brazil
            "Quadra 1, 72750-100, Brazil",                     # between two states' ranges
            "9615 Example St, Springfield",                    # house number, not a Dutch postcode
            "9615 NE Example St, Springfield",
            "1 Example St, Cannon Beach, OR 97110",            # US ZIP, also a Guadeloupe code
            "1 Example St, Atlanta, Georgia 30303, France",    # names another country
            "1 Example Rd 048616",                             # digits only, nothing says Singapore
            "1 High St, St Peter Port, Guernsey GY96 4VV",     # no such area, though GY9 exists
            "1 Rue X, 75380 Paris, France",                    # a CEDEX-only code without CEDEX
            "1 High St, St Peter Port GY1 1AA, France",        # names another country
        )])

    @unittest.skipIf(core.yaml is None, "PyYAML is not installed")
    def test_built_in_defaults_match_config_yaml(self):
        from_file = core.load_config()
        with mock.patch.object(core, "yaml", None):
            self.assertEqual(core.load_config(), from_file)


if __name__ == "__main__":
    unittest.main()
