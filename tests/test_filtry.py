"""Nezávislé geometrické zkoušky na umělých tvarech bez sítě a fotografií."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from pyproj import Transformer
from shapely import LineString, Point, box
from shapely.affinity import translate
from shapely.geometry import mapping

from scripts import filtry


class TestFiltry(unittest.TestCase):
    def setUp(self):
        pracovni = tempfile.TemporaryDirectory()
        self.addCleanup(pracovni.cleanup)
        self.adresar = Path(pracovni.name)
        self.x, self.y = -720000, -1050000
        self.do_wgs = Transformer.from_crs(5514, 4326, always_xy=True)

    def vrstva(self, jmeno, *tvary):
        data = {"type": "FeatureCollection", "features": []}
        for tvar in tvary:
            wgs = filtry.preved(translate(tvar, self.x, self.y), self.do_wgs)
            data["features"].append({"type": "Feature", "properties": {}, "geometry": mapping(wgs)})
        soubor = self.adresar / (jmeno + " s mezerami.geojson")
        soubor.write_text(json.dumps(data), encoding="utf-8")
        return str(soubor)

    def filtr(self, *volby):
        cesta = self.adresar / "body.csv"
        a = filtry.argumenty().parse_args([*volby, "-o", str(cesta)])
        body = filtry.vyber(a)
        filtry.uloz(cesta, body)
        with cesta.open(encoding="utf-8") as f:
            return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]

    def test_voda_ponecha_malou_plochu_a_pohled_od_stozaru(self):
        volby = [
            "voda",
            "--vedeni",
            self.vrstva("drat", LineString([(0, -180), (0, 130)])),
            "--stozary",
            self.vrstva("stozar", Point(0, 0)),
            "--voda",
            self.vrstva("rybnik", box(-35, 100, 35, 150)),
        ]
        (pohled,) = self.filtr(*volby)
        self.assertAlmostEqual(pohled["x"], self.x, delta=0.1)
        self.assertAlmostEqual(pohled["y"], self.y - 60, delta=0.1)
        self.assertAlmostEqual(filtry.rozdil(pohled["azimut"], 0), 0, delta=0.1)
        self.assertFalse(self.filtr(*volby, "--plocha", "5000"))

    def test_skala_hleda_domy_ve_smeru_cesty(self):
        volby = [
            "skala",
            "--skaly",
            self.vrstva("skalni utvar", Point(0, 0)),
            "--cesty",
            self.vrstva("cesta", LineString([(-50, 5), (50, 5)])),
            "--domy",
            self.vrstva("domy", Point(100, 0), Point(110, 10), Point(120, 25)),
        ]
        vysledek = self.filtr(*volby)
        self.assertTrue(vysledek)
        self.assertTrue(all(abs(p["azimut"] - 90) < 0.1 for p in vysledek))
        self.assertFalse(self.filtr(*volby, "--pocet", "4"))
        self.assertFalse(self.filtr(*volby, "--odstup", "2"))

    def test_louka_vybira_strom_u_hrany_pole(self):
        volby = [
            "louka",
            "--louky",
            self.vrstva("trava", box(-8, -8, 8, 8)),
            "--stromy",
            self.vrstva("stromy", Point(200, 0), Point(0, -350)),
            "--pole",
            self.vrstva("pole", box(214, -100, 315, 100)),
        ]
        (pohled,) = self.filtr(*volby, "--posun", "20")
        self.assertAlmostEqual(pohled["azimut"], 70, delta=0.1)
        self.assertAlmostEqual(pohled["vzdalenost_m"], 200, delta=0.1)
        self.assertFalse(self.filtr(*volby, "--odstup", "10"))
        self.assertEqual(len(self.filtr(*volby[:-2])), 2)

    def test_znacka_vpravo_vybere_spravny_smer_bez_zavislosti_na_poradi_linie(self):
        znacka = self.vrstva("znacka", Point(5, 0))
        for sign in (-1, 1):
            osa = self.vrstva("osa", LineString([(0, sign * 150), (0, -sign * 150)]))
            vysledek = self.filtr(
                "silnice",
                "--silnice",
                osa,
                "--znacky",
                znacka,
                "--strana",
                "prava",
                "--limit",
                "3",
            )
            self.assertEqual(len(vysledek), 3)
            self.assertTrue(all(p["y"] < self.y for p in vysledek))
            self.assertTrue(all(abs(filtry.rozdil(p["azimut"], 0)) < 0.1 for p in vysledek))

    def test_spojeni_dodatkovych_znacek(self):
        cesta = self.adresar / "sdz.json"
        druha = self.adresar / "dodatkove.json"
        body = {
            "geometryType": "esriGeometryPoint",
            "spatialReference": {"wkid": 4326},
            "features": [
                {"geometry": {"x": 14.1, "y": 50.1}, "attributes": {"ID_STAN": "S1"}},
                {"geometry": {"x": 14.2, "y": 50.2}, "attributes": {"ID_STAN": "S2"}},
            ],
        }
        tabulky = {"features": [{"attributes": {"ID_ZNACENI": "S1"}}]}
        cesta.write_text(json.dumps(body), encoding="utf-8")
        druha.write_text(json.dumps(tabulky), encoding="utf-8")
        ids = filtry.stanoviste([druha])
        self.assertEqual(len(filtry.nacti([cesta], "znacky", ids)), 1)
        self.assertEqual(len(filtry.nacti([cesta], "znacky")), 2)
        body["exceededTransferLimit"] = True
        cesta.write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "neúplná"):
            filtry.nacti([cesta], "znacky")

    def test_stejne_stanoviste_protilehle_smery(self):
        p = Point(0, 0)
        navrhy = [filtry.Navrh(p, az, cena, p) for az, cena in [(359, 2), (1, 1), (180, 3)]]
        self.assertEqual([v.azimut for v in filtry.oddel(navrhy, 5, 10)], [1, 180])

    def test_chybny_souradnicovy_system(self):
        cesta = self.adresar / "body.geojson"
        data = {
            "type": "FeatureCollection",
            "features": [{"geometry": mapping(Point(self.x, self.y))}],
        }
        cesta.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "délku a šířku"):
            filtry.nacti([cesta], "stromy")


if __name__ == "__main__":
    unittest.main()
