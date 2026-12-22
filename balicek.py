"""Sestav instalační archiv bez fotek, testů a soukromých pracovních souborů."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

KOREN = Path(__file__).resolve().parent
JMENO = "geolokace-fotografii-cr"
SOUBORY = [
    "SKILL.md",
    "LICENSE.md",
    "LICENSES/MIT.txt",
    "requirements.txt",
    "agents/openai.yaml",
    "assets/srovnani.html",
    "assets/pisma/SourceSans3-Regular.ttf",
    "assets/pisma/SourceSans3-Semibold.ttf",
    "assets/pisma/LICENSE.md",
    *[
        f"scripts/{jmeno}.py"
        for jmeno in (
            "rozhrani",
            "snimek",
            "zdroje",
            "copernicus",
            "filtry",
            "druzice",
            "obzor",
            "kamera",
            "teren",
            "pocasi",
            "zprava",
        )
    ],
    *[
        f"references/{jmeno}.md"
        for jmeno in (
            "algoritmy",
            "zdroje",
            "filtry",
            "druzice",
            "vystupy",
        )
    ],
]

FILM = "geolokacni-film"
FILM_SOUBORY = [
    "SKILL.md",
    "LICENSE.md",
    "LICENSES/MIT.txt",
    "requirements.txt",
    "agents/openai.yaml",
    "assets/pisma/SourceSans3-Regular.ttf",
    "assets/pisma/SourceSans3-Semibold.ttf",
    "assets/pisma/LICENSE.md",
    "references/volby.md",
    "references/vyroba.md",
    "scripts/film.py",
    "scripts/github.py",
    "scripts/obraz.py",
    "scripts/profily.py",
    "scripts/skladba.py",
]
BALICKY = {JMENO: SOUBORY, FILM: FILM_SOUBORY}


def sestav(cil, skill=JMENO):
    """Pevný seznam složek a souborů chrání soukromí i při balení pracovní kopie."""
    obsah = {}
    for nazev in BALICKY[skill]:
        soubor = KOREN / "skills" / skill / nazev
        if soubor.resolve() != soubor or not soubor.is_file():
            raise ValueError(f"Chybí soubor nebo jde o odkaz mimo balíček – {nazev}")
        obsah[nazev] = soubor.read_bytes()
    if f"name: {skill}\n" not in obsah["SKILL.md"].decode("utf-8").split("---", 2)[1]:
        raise ValueError("Název v SKILL.md nesouhlasí s názvem složky.")
    cil.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(cil, "w") as archiv:
        for jmeno, data in obsah.items():
            polozka = ZipInfo(f"{skill}/{jmeno}", date_time=(2026, 1, 1, 0, 0, 0))
            polozka.create_system = 3
            polozka.external_attr = 0o100644 << 16
            archiv.writestr(polozka, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(cil) as archiv:
        if archiv.testzip() is not None:
            raise OSError("Chyba kontrolního součtu archivu.")


if __name__ == "__main__":
    for skill, soubory in BALICKY.items():
        cil = KOREN / "balicky" / f"{skill}.zip"
        sestav(cil, skill)
        print(f"{cil.name} · {len(soubory)} souborů · {cil.stat().st_size:,} bajtů".replace(",", " "))
