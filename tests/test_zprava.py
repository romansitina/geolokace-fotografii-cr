"""Kontroly exportu se syntetickými daty. Testy nevolají síť."""
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from scripts import zprava


class TestZprava(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.slozka = Path(tmp.name) / "Výhled z louky"
        self.slozka.mkdir()
        self.soubor = self.slozka / "zadani.json"
        Image.new("RGB", (480, 250), "green").save(self.slozka / "foto.jpg")
        Image.new("RGB", (480, 250), "orange").save(self.slozka / "render.png")
        self.vstup = {
            "nazev": "Příčný hřbet",
            "zaver": "Přesnost < 20 m zatím nelze tvrdit.",
            "foto": "foto.jpg",
            "render": "render.png"
        }

    def uloz(self, **zmeny):
        self.vstup.update(zmeny)
        self.soubor.write_text(json.dumps(self.vstup), encoding="utf-8")

    def test_stranka_se_snimkem_4_3(self):
        for jmeno in ["foto.jpg", "render.png", "prekryv.png"]:
            Image.new("RGB", (500, 375), "green").save(self.slozka / jmeno)
        self.uloz(legenda="Obě linie jsou měřené na snímku. " * 4,
                  poznamka="Nastavení kamery ovlivňuje polohu hřbetů. " * 4,
                  prekryv="prekryv.png", autorstvi="Zdroj dat a fotografie.",
                  parametry=[["Azimut", "70°"]])
        d = zprava.nacti_popis(self.soubor)
        dokument = zprava.Zprava(self.slozka / "publikace.pdf", d["nazev"])
        dokument.dvojice(d, zprava.nacti_obrazky(d, self.slozka))
        self.assertEqual(dokument.strana, 1)
        self.assertLessEqual(dokument.y, zprava.V - 35)
        dokument.c.save()

    def test_sablona(self):
        zprava.zapis_sablonu(self.soubor)
        with self.assertRaises(FileExistsError):
            zprava.zapis_sablonu(self.soubor)
        self.assertEqual(zprava.nacti_popis(self.soubor)["foto"], "foto.jpg")

    def test_export(self):
        self.uloz()
        jpg, html, pdf = zprava.vytvor(self.soubor, self.slozka / "výsledky")
        with Image.open(jpg) as im:
            self.assertEqual(im.format, "JPEG")
            self.assertGreater(im.width, 2 * 480)
        obsah = html.read_text(encoding="utf-8")
        self.assertIn("Příčný hřbet", obsah)
        self.assertIn("&lt; 20", obsah)
        self.assertIn("data:image/jpeg;base64,", obsah)
        self.assertNotIn(str(self.slozka), obsah)
        self.assertNotIn('id="volba"', obsah)
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))

    def test_transparentni_prekryv_a_graf(self):
        vrstva = Image.new("RGBA", (480, 250))
        vrstva.putpixel((1, 1), (255, 0, 0, 255))
        vrstva.save(self.slozka / "cary.png")
        (self.slozka / "body.csv").write_text("x,y,z\n0,100,103\n1,105,104\n", encoding="utf-8")
        profil = {"csv": "body.csv", "x": "x", "rady": [["Foto", "y"], ["Model", "z"]]}
        self.uloz(prekryv="cary.png", profil=profil, rozbor=[["Shoda", "Odchylka 2 px."]])
        d = zprava.nacti_popis(self.soubor)
        obrazy = zprava.nacti_obrazky(d, self.slozka)
        self.assertEqual(obrazy["prekryv"].getpixel((1, 1)), (255, 0, 0))
        self.assertEqual(obrazy["prekryv"].getpixel((0, 0)), obrazy["foto"].getpixel((0, 0)))
        self.assertEqual(zprava.nacti_profil(profil, self.slozka)[-1], [2.0])
        _, html, pdf = zprava.vytvor(self.soubor)
        self.assertIn('id="volba"', html.read_text(encoding="utf-8"))
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))

    def test_graf_ze_dvou_csv(self):
        foto, model = self.slozka / "foto.csv", self.slozka / "profil.csv"
        foto.write_text("x,y\n3,21\n0,30\n1,40\n", encoding="utf-8")
        model.write_text("x,y,blizky_y\n0,32,99\n1,,88\n2,50,80\n3,17,77\n", encoding="utf-8")
        data = zprava.nacti_profil({"foto": "foto.csv", "model": "profil.csv"}, self.slozka)
        self.assertEqual(data[1], (0, 3))
        self.assertEqual(data[-1], [3.0])
        self.uloz()
        _, _, pdf = zprava.vytvor(self.soubor, graf=[foto, model])
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))

    def test_nesouhlas_rozmeru(self):
        self.uloz()
        Image.new("RGB", (480, 230)).save(self.slozka / "render.png")
        with self.assertRaisesRegex(ValueError, "jiné rozměry"):
            zprava.vytvor(self.soubor)

    def test_nebezpecny_odkaz(self):
        self.uloz(mapa="javascript:alert(1)")
        with self.assertRaisesRegex(ValueError, "https"):
            zprava.vytvor(self.soubor)

    def test_ochrana_vstupu(self):
        self.uloz(foto="srovnani.jpg")
        (self.slozka / "foto.jpg").rename(self.slozka / "srovnani.jpg")
        with self.assertRaisesRegex(ValueError, "shoduje"):
            zprava.vytvor(self.soubor)

    def test_opakovane_x(self):
        (self.slozka / "body.csv").write_text("x,y,z\n1,5,7\n1,4,0\n", encoding="utf-8")
        profil = {"csv": "body.csv", "x": "x", "rady": [["Foto", "y"], ["Model", "z"]]}
        with self.assertRaisesRegex(ValueError, "duplicit"):
            zprava.nacti_profil(profil, self.slozka)


if __name__ == "__main__":
    unittest.main()
