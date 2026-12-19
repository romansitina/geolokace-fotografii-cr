"""Kontroly souřadnic i návaznosti sousedních dlaždic bez síťových dotazů."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from scripts import copernicus

try:
    import rasterio
except ImportError:
    rasterio = None


class TestAdresy(unittest.TestCase):
    def test_kody_produktu(self):
        for rozliseni, kod in [(30, 10), (90, 30)]:
            klic = f"Copernicus_DSM_COG_{kod}_N49_00_E014_00_DEM"
            self.assertEqual(
                copernicus.adresa(49, 14, rozliseni),
                f"https://copernicus-dem-{rozliseni}m.s3.amazonaws.com/{klic}/{klic}.tif",
            )

    def test_hranice_a_krok(self):
        x0, y0, n = copernicus.vyrez((50.5, 15), 430, 90)
        self.assertEqual(n, 5)
        bunky = copernicus.potrebne(x0, y0, n, 90, 90)
        self.assertEqual([(i, j) for i, j, _ in bunky], [(50, 14), (50, 15)])
        with self.assertRaises(ValueError):
            copernicus.vyrez((15, 50.5), 300, 90)
        with self.assertRaises(ValueError):
            copernicus.vyrez((50.5, 15), 300, 0)


@unittest.skipIf(rasterio is None, "Volitelná knihovna rasterio chybí.")
class TestPrevod(unittest.TestCase):
    def setUp(self):
        pracovni = tempfile.TemporaryDirectory()
        self.addCleanup(pracovni.cleanup)
        self.slozka = Path(pracovni.name)
        self.vystup = self.slozka / "vysledek.npz"

    def vytvor(self, lon):
        nazev = copernicus.adresa(50, lon, 90).rsplit("/", 1)[1]
        w, h = 800, 1200
        # Rovinná výšková funkce v souřadnicích zdroje, spojitá přes hranici dlaždic.
        y = 51 - np.arange(h)[:, None] / h
        x = lon + np.arange(w)[None, :] / w
        z = 300 + (x - 15) * 200 + (y - 50.5) * 50
        transform = rasterio.transform.from_origin(lon - 0.5 / w, 51 + 0.5 / h, 1 / w, 1 / h)
        with rasterio.open(
            self.slozka / nazev,
            "w",
            driver="GTiff",
            width=w,
            height=h,
            count=1,
            dtype="float32",
            crs="EPSG:4326",
            transform=transform,
        ) as dst:
            dst.write(z.astype("float32"), 1)
            dst.update_tags(AREA_OR_POINT="Point")

    def test_spojeni_a_poloha_stredu(self):
        self.vytvor(14)
        self.vytvor(15)
        copernicus.preved(self.slozka, self.vystup, (50.5, 15), 900, 90, 30)
        with np.load(self.vystup, allow_pickle=False) as data:
            self.assertEqual(data["z"].shape, (30, 30))
            x, y = np.meshgrid(
                data["x0"] + (np.arange(30) + 0.5) * data["krok"],
                data["y0"] - (np.arange(30) + 0.5) * data["krok"],
            )
            lon, lat = copernicus.Z_MAPY.transform(x, y)
            ocekavane = 300 + (lon - 15) * 200 + (lat - 50.5) * 50
            np.testing.assert_allclose(data["z"], ocekavane, atol=0.0002, rtol=0)
        info = json.loads(self.vystup.with_suffix(".npz.zdroje.json").read_text(encoding="utf-8"))
        self.assertEqual(info["chybejici_bunky"], 0)
        self.assertEqual(len(info["dlazdice"]), 2)
        self.assertTrue(all(len(d["sha256"]) == 64 for d in info["dlazdice"]))

    def test_chybejici_dlazdice(self):
        with self.assertRaises(FileNotFoundError):
            copernicus.preved(self.slozka, self.vystup, (50.5, 15), 900, 90)
        self.assertFalse(self.vystup.exists())


if __name__ == "__main__":
    unittest.main()
