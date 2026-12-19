"""Ověření geometrie bez internetu a bez skutečných fotografií."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from scripts import kamera, obzor, snimek, teren


class Vypocet(unittest.TestCase):
    def setUp(self):
        p = tempfile.TemporaryDirectory()
        self.addCleanup(p.cleanup)
        self.d = Path(p.name)
        self.foto = self.d / "foto.png"
        self.model = self.d / "teren.npz"
        self.x, self.y = -700000, -1050000
        self.k = self.d / "kamera.json"
        self.k.write_text(
            json.dumps(
                dict(x=self.x, y=self.y, azimut=0, fov=60, sklon=0, naklon=0, oko=2, dosah=100)
            ),
            encoding="utf-8",
        )
        self.zapis(np.full((241, 241), 400))
        data = np.zeros((100, 160, 3), dtype=np.uint8)
        data[:51] = 220
        Image.fromarray(data).save(self.foto)

    def zapis(self, z):
        np.savez(self.model, z=z, x0=self.x - 120.5, y0=self.y + 120.5, krok=1)

    def test_cteni(self):
        m = teren.Model(self.model)
        self.assertAlmostEqual(m.oko(self.x, self.y, 2), 402)
        with self.assertRaises(ValueError):
            m.oko(self.x + 200, self.y, 2)
        with self.assertRaises(ValueError):
            m.oko(self.x, self.y, 0)

    def test_snimek(self):
        report = snimek.zpracuj(self.foto, self.d / "orez.png", (5, 4, 40, 44))
        self.assertEqual(report["rozmery_pracovni"], (35, 40))
        self.assertFalse(report["obsahuje_polohu"])
        with self.assertRaises(ValueError):
            snimek.zpracuj(self.foto, self.foto)
        with self.assertRaises(ValueError):
            snimek.zpracuj(self.foto, self.d / "chyba.jpg", (0, 0, 161, 100))

    def test_prahovani_a_spolecne_sloupce(self):
        a, b = self.d / "a.csv", self.d / "b.csv"
        obzor.zmer(self.foto, a, (30, 65), 90, (10, 130))
        x, y = obzor.profil(a)
        np.testing.assert_array_equal(x, np.arange(10, 130))
        np.testing.assert_array_equal(y, 51)
        b.write_text("x,y\n0,99\n10,52\n20,48\n30,\n", encoding="utf-8")
        res = obzor.rozdil(a, b)
        self.assertEqual(res["sloupce"], 2)
        self.assertEqual(res["mae_px"], 2)

    def test_stred_pixelu_a_zakryt(self):
        args = json.loads(self.k.read_text(encoding="utf-8"))
        z = np.full((241, 241), 400)
        z[60:65, :] = 402.0
        self.zapis(z)
        vystup = teren.projekce(teren.Model(self.model), args, 160, 100)
        self.assertAlmostEqual(vystup[0][80], 49.5, delta=0.03)
        self.assertTrue(np.all(np.isnan(vystup[2][:49])))
        self.assertLess(float(vystup[2][51, 80]), 61)
        teren.spust(self.model, self.foto, self.k, self.d)
        self.assertIn("mapy.cz", (self.d / "poloha.json").read_text(encoding="utf-8"))
        for jmeno in ["linky", "render", "prekryv"]:
            with Image.open(self.d / f"{jmeno}.png") as im:
                self.assertEqual(im.size, (160, 100))

    def test_celociselna_kamera(self):
        body = np.array(
            [
                [self.x + dx, self.y + dy, 402 + dz]
                for dx, dy, dz in [(0, 40, 0), (-12, 50, 5), (12, 60, -2), (5, 30, 7), (14, 80, 2)]
            ]
        )
        uv, hl = kamera.promitni([self.x, self.y, 402, 0, 60, 0, 0], body, 160, 100)
        np.testing.assert_allclose(uv[0], [79.5, 49.5], atol=0.002)
        self.assertTrue((hl > 0).all())
        cesta = self.d / "kotvy.csv"
        lines = ["x,y,z,u,v,role"]
        for i, (b, u) in enumerate(zip(body, uv)):
            lines.append(",".join(map(str, [*b, *u, "kontrola" if not i else "ladit"])))
        cesta.write_text("\n".join(lines), encoding="utf-8")
        for uprav in [False, True]:
            kamera.spust(self.model, self.foto, self.k, cesta, self.d / "vystup", uprav)
            vysl = json.loads((self.d / "vystup" / "kamera.json").read_text(encoding="utf-8"))
            self.assertAlmostEqual(vysl["x"], self.x, delta=0.02)

    def test_hledani_pohledu(self):
        y, x = np.mgrid[-120:121, -120:121]
        z = (
            400
            + 8 * np.exp(-((y + 70) ** 2 + (x - 12) ** 2) / 150)
            + 13 * np.exp(-((y + 55) ** 2 + (x + 16) ** 2) / 115)
        )
        self.zapis(z)
        teren.spust(self.model, self.foto, self.k, self.d)
        body = self.d / "body.csv"
        body.write_text(f"x,y\n{self.x},{self.y}\n{self.x + 23},{self.y + 12}\n", encoding="utf-8")
        obzor.hledej(
            self.model,
            body,
            self.d / "profil.csv",
            (160, 100),
            self.d,
            (-18, 20, 2),
            [50, 60, 70],
            (3, 90),
            2,
            3,
            2,
            False,
        )
        vysl = json.loads((self.d / "kamera-1.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(vysl["x"], self.x)
        self.assertAlmostEqual(vysl["fov"], 60, delta=2)
        self.assertLess(abs((vysl["azimut"] + 180) % 360 - 180), 1)
