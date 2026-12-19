"""Nezávislé kontroly bez stahování skutečných záběrů."""
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
from PIL import Image

from scripts import druzice as d


class TestDruzice(unittest.TestCase):
    def test_sentinel(self):
        r = np.full((1, 5), 2000)
        qa = np.array([[4, 5, 6, 8, 11]])
        index = d.ndvi(r, r*2, qa, "sentinel", -1000)
        np.testing.assert_allclose(index, [[.5, .5, np.nan, np.nan, np.nan]])
        with self.assertRaisesRegex(ValueError, "posun"):
            d.ndvi(r, r*2, qa, "sentinel")

    def test_landsat(self):
        qa = np.array([[64, 1, 2, 4, 8, 16, 32]])
        r = np.full(qa.shape, 10000)
        index = d.ndvi(r, r*2, qa, "landsat")
        self.assertAlmostEqual(float(index[0, 0]), .275/.425, places=6)
        self.assertTrue(np.all(np.isnan(index[:, 1:])))

    def test_odkazy(self):
        adresy = d.odkazy("S2A_MSIL2A_TEST", [13, 49, 14, 50], [120, 80])
        q = parse_qs(urlsplit(adresy["pasma.tif"]).query)
        self.assertEqual(q["assets"], ["B04", "B08"])
        self.assertIn("assets=SCL", adresy["maska.tif"])
        self.assertNotIn("bilinear", adresy["maska.tif"])
        with self.assertRaises(ValueError):
            d.odkazy("S2A_TEST", [14, 49, 13, 50], [120, 80])

    def test_hranice(self):
        rgb = np.array([[[82, 50, 50], [109, 100, 100], [150, 100, 104],
                         [150, 100, 100], [255, 0, 0]]], dtype=np.uint8)
        np.testing.assert_allclose(d.ornice(rgb)[0], [[0, 0, 0, 50*180/175, 0]], rtol=1e-6)

    def test_opakovane_dny(self):
        with tempfile.TemporaryDirectory() as slozka:
            soubory = []
            for r in (150, 170, 140, 120):
                cesta = Path(slozka) / f"{r}.png"
                Image.new("RGB", (4, 4), (r, 100, 100)).save(cesta)
                soubory.append(cesta)
            snimky = {1: soubory[:2], 2: soubory[2:3], 3: soubory[3:]}
            druha, treti = 40*180/172, 20*180/166
            np.testing.assert_allclose(d.sluc(snimky)["skore"], druha, rtol=1e-6)
            oblast = d.sluc(snimky, True)
            np.testing.assert_allclose(oblast["skore"], .75*(druha+treti)/2, rtol=1e-6)
            self.assertTrue((oblast["dny"] == 3).all())
            with self.assertRaises(ValueError):
                d.sluc({1: soubory})

    def test_souhrn(self):
        a = np.zeros((10, 10))
        a.flat[:2] = 50
        self.assertEqual(d.agreguj(a, False)["souhrn"][0, 0], 20)
        p = np.zeros((10, 10))
        p[4, 4] = 1
        d.zohledni(a, {"adresy": p}, False)
        d.zohledni(a, {"worldcover": p}, False)
        self.assertEqual(float(a.max()), 0)
