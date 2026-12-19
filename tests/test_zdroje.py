"""Testy bez sítě. Používají umělé hodnoty a falešné odpovědi služeb."""

import io
import unittest
from datetime import date
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from scripts import pocasi, zdroje


class TestZdroje(unittest.TestCase):
    def test_strankovani(self):
        popis = {
            "name": "příklad",
            "fields": [{"type": "esriFieldTypeOID", "name": "id"}],
            "maxRecordCount": 2,
            "advancedQueryCapabilities": {"supportsPagination": True},
        }
        z = Mock()
        z.json.side_effect = [
            popis,
            {"features": [{"id": 5}], "exceededTransferLimit": True},
            {"features": [{"id": 8}, {"id": 9}], "properties": {"exceededTransferLimit": True}},
            {"features": [{"id": 10}]},
        ]
        data = zdroje.objekty(z, "zabaged", 14, (-700000, -1000000, -699998, -999998))
        self.assertEqual([p["id"] for p in data["features"]], [5, 8, 9, 10])
        dotazy = [d.kwargs for d in z.json.call_args_list[1:]]
        self.assertEqual([d["resultOffset"] for d in dotazy], [0, 1, 3])
        self.assertTrue(all(d["outSR"] == 4326 and d["resultRecordCount"] == 2 for d in dotazy))
        z.json.side_effect = [popis, {"features": [{"id": 1}, {"id": 1}]}]
        with self.assertRaisesRegex(ValueError, "opakuje"):
            zdroje.objekty(z, "ruian", 7, (0, 0, 1, 1))

    def test_dopravni_znacky(self):
        z = Mock()
        z.json.return_value = {
            "features": [
                {"attributes": {"ID_ZNACENI": "1", "porcislo": 2, "nazev": "E 06"}},
                {"attributes": {"ID_ZNACENI": "1", "porcislo": 1, "nazev": "A 22"}},
                {"attributes": {"ID_ZNACENI": "2", "porcislo": 1, "nazev": "A22"}},
            ]
        }
        p = [{"properties": {"ID_STAN": k}} for k in ["1", "2"]]
        zdroje.pripoj_znacky(z, p)
        self.assertEqual(p[0]["properties"]["znacky"][0]["nazev"], "A 22")
        self.assertEqual(zdroje.vyber_znacky(p, ["A22", "E6"]), [p[0]])
        v = [[1, 2, 0, None], [3, 4, 0, None]]
        zdroje.zkrat_souradnice(v)
        self.assertEqual(v, [[1, 2], [3, 4]])

    def test_rozsah(self):
        self.assertEqual(
            zdroje.rozsah((-600000, -1000000), 40), (-600020, -1000020, -599980, -999980)
        )
        with self.assertRaises(ValueError):
            zdroje.rozsah((-1000000, -600000), 40)
        with self.assertRaises(ValueError):
            zdroje.rastr(None, "dmr5g", (0, 0, 31, 31), 10)

    def test_vysky(self):
        z = Mock()
        data = np.array([[403, -9999], [440, 441]], dtype=np.float32)
        f = io.BytesIO()
        Image.fromarray(data).save(f, "TIFF")
        z.data.return_value = f.getvalue()
        vysky = zdroje.rastr(z, "dmr5g", (0, 0, 4, 4), 2)
        self.assertTrue(np.isnan(vysky[0, 1]))
        self.assertEqual(vysky[1, 0], 440)
        self.assertEqual(z.data.call_args.kwargs["pixelType"], "F32")

    def test_navaznost_dlazdic(self):
        def dlazdice(z, typ, okraje, w, h, rok):
            x0, y1, x1, y0 = okraje
            self.assertEqual((x1 - x0, y0 - y1), (w, h))
            return x0 + np.arange(w) + (3 - y0 + np.arange(h)[:, None]) * 3

        with patch.object(zdroje, "ROZMER_DLAZDICE", 2), patch.object(zdroje, "obrazek", dlazdice):
            data = zdroje.rastr(None, "dmr5g", (0, 0, 3, 3), 1)
        np.testing.assert_array_equal(data, np.arange(9).reshape(3, 3))


class TestPocasi(unittest.TestCase):
    def test_prah(self):
        self.assertEqual(pocasi.shoda([(80, 0), (95, 0)]), (2, 1, 0.8))
        self.assertEqual(pocasi.shoda([(79, 0), (95, 0)]), (2, 0, 0.79))
        self.assertEqual(pocasi.shoda([(20, 0), (5, 0)], jasno=True), (2, 1, 0.8))
        self.assertEqual(pocasi.shoda([(None, None), (90, 0)]), (1, None, 0.9))
        self.assertEqual(pocasi.shoda([(None, 0), (90, None)]), (0, None, None))
        self.assertLess(pocasi.shoda([(99, 0.5), (99, 0)])[-1], 0.5)

    def test_zimni_cas(self):
        # Dvě skutečné hodiny mají stejný začátek na ciferníku, ale odlišný posun od UTC.
        data = {
            "utc_offset_seconds": 0,
            "hourly": {
                "time": ["2024-10-27T01:00", "2024-10-27T02:00"],
                "cloud_cover_cerra": [0, 90],
                "cloud_cover_era5": [1, 99],
                "precipitation_cerra": [0, 0],
                "precipitation_era5": [0, 0],
            },
        }
        den = date(2024, 10, 27)
        radky = list(pocasi.hodiny(data, den, den, [2, 3], 80, False))
        self.assertEqual(len(radky), 2)
        self.assertTrue(radky[0][0].endswith("+02:00"))
        self.assertTrue(radky[1][0].endswith("+01:00"))


if __name__ == "__main__":
    unittest.main()
