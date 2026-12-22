"""Samostatnost filmu, maskování dat, synchronizace tiků a dekódování exportu."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from PIL import Image
from scipy.io import wavfile

SKRIPTY = Path(__file__).resolve().parents[1] / "skills" / "geolokacni-film" / "scripts"
SKIA = find_spec("skia") is not None


class TestFilm(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.adresar = Path(tmp.name) / "Zkouška střihu"
        self.adresar.mkdir()

    def spust(self, skript, *argumenty, uspech=True):
        vysledek = subprocess.run(
            [sys.executable, str(SKRIPTY / skript), *argumenty],
            cwd=self.adresar,
            check=False,
            text=True,
            capture_output=True,
        )
        self.assertEqual(vysledek.returncode == 0, uspech, vysledek.stderr)

    def plan(self, **zmeny):
        p = {
            "duration": 2,
            "size": [180, 320],
            "fps": 12,
            "music": {"style": "none"},
            "scenes": [
                {"start": 0, "image": "fotka.png", "chapter": "Začátek"},
                {
                    "start": 1,
                    "profiles": "data.json",
                    "ticks": True,
                    "rates": [[0, 1, 2]],
                },
            ],
        }
        p.update(zmeny)
        (self.adresar / "film.json").write_text(json.dumps(p), encoding="utf-8")

    def profily(self):
        (self.adresar / "foto.csv").write_text("x,y\n0,2\n1,3\n2,\n3,4\n4,2\n")
        (self.adresar / "test.csv").write_text("x,y\n0,4\n1,2\n2,9\n4,3\n")
        self.spust(
            "profily.py",
            "foto.csv",
            "test.csv",
            "foto.csv",
            "--rozmer",
            "5",
            "10",
            "-o",
            "data.json",
        )
        return json.loads((self.adresar / "data.json").read_text())

    def test_spolecne_sloupce_a_mezery(self):
        data = self.profily()
        self.assertIsNone(data["observed"][2])
        self.assertIsNone(data["profiles"][0]["y"][3])
        self.assertEqual(data["profiles"][0]["count"], 3)
        self.assertAlmostEqual(data["profiles"][0]["mae"], 4 / 3)
        self.assertEqual(data["profiles"][1]["mae"], 0)

    def test_tiky_podle_casu_scen(self):
        self.plan()
        self.spust("skladba.py", "film.json", "vysledek.wav")
        sr, a = wavfile.read(self.adresar / "vysledek.wav")
        self.assertEqual(a.shape, (2 * sr, 2))
        self.assertFalse(a[:sr].any())
        for i in [sr, sr + sr // 2]:
            self.assertTrue(a[i : i + 100].any())
            self.assertFalse(a[i + sr // 5 : i + sr // 2].any())

    def test_vlastni_klavirni_motiv_zacina_v_zadanem_case(self):
        self.plan(music={"style": "piano", "notes": [[0.4, 24, 1, 0.2]]})
        self.spust("skladba.py", "film.json", "klavir.wav")
        sr, a = wavfile.read(self.adresar / "klavir.wav")
        start = round(sr * 0.4)
        self.assertFalse(a[:start].any())
        self.assertTrue(a[start : start + 200].any())

    @unittest.skipUnless(SKIA, "Bez Skia se nevykresluje obraz.")
    def test_nesouhlas_mae_a_tempa(self):
        data = self.profily()
        self.plan(scenes=[{"start": 0, "profiles": "data.json", "rates": [[0, 2, 3]]}])
        self.spust("film.py", "film.json", "chyba.png", uspech=False)
        self.plan(scenes=[{"start": 0, "profiles": "data.json", "rates": [[0, 2, 1]]}])
        self.spust("film.py", "film.json", "graf.png")
        data["profiles"][0]["mae"] = 0.1
        (self.adresar / "data.json").write_text(json.dumps(data))
        self.spust("film.py", "film.json", "chyba.png", uspech=False)
        self.assertFalse((self.adresar / "chyba.png").exists())

    @unittest.skipUnless(
        SKIA and shutil.which("ffmpeg") and shutil.which("ffprobe"),
        "Export vyžaduje Skia a FFmpeg.",
    )
    def test_svisle_video_a_ochrana_starsi_verze(self):
        self.profily()
        self.plan()
        Image.new("RGB", (120, 180), "navy").save(self.adresar / "fotka.png")
        self.spust("film.py", "film.json", "film.mp4")
        cesta = self.adresar / "film.mp4"
        puvodni = cesta.read_bytes()
        self.assertGreater(len(puvodni), 1000)
        self.spust("film.py", "film.json", "film.mp4", uspech=False)
        self.assertEqual(cesta.read_bytes(), puvodni)

    @unittest.skipUnless(
        SKIA and shutil.which("ffmpeg") and shutil.which("ffprobe"),
        "Export vyžaduje Skia a FFmpeg.",
    )
    def test_kopie_pro_github_readme(self):
        self.profily()
        self.plan(size=[320, 180], credits="Zdroj měření")
        Image.new("RGB", (320, 180), "navy").save(self.adresar / "fotka.png")
        self.spust("film.py", "film.json", "film.mp4")
        self.spust("github.py", "film.mp4", "ukázka.mp4")
        cesta = self.adresar / "ukázka.mp4"
        data = cesta.read_bytes()
        self.assertLessEqual(len(data), 9_500_000)
        self.assertLess(data.index(b"moov"), data.index(b"mdat"))
        info = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-of",
                    "json",
                    "-show_format",
                    "-show_streams",
                    "-show_chapters",
                    str(cesta),
                ]
            )
        )
        obraz, zvuk = info["streams"][:2]
        self.assertEqual((obraz["width"], obraz["height"]), (1280, 720))
        self.assertEqual((obraz["codec_name"], obraz["pix_fmt"]), ("h264", "yuv420p"))
        self.assertEqual((obraz["avg_frame_rate"], obraz["nb_frames"]), ("30/1", "60"))
        self.assertEqual((zvuk["codec_name"], zvuk["channels"]), ("aac", 2))
        self.assertAlmostEqual(float(zvuk["duration"]), 2, delta=0.04)
        self.assertEqual(info["format"]["tags"]["comment"], "Zdroj měření")
        self.assertEqual(info["chapters"][0]["tags"]["title"], "Začátek")
        self.spust("github.py", "film.mp4", "ukázka.mp4", uspech=False)
        self.assertEqual(cesta.read_bytes(), data)
