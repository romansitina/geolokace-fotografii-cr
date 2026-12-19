"""Srovná zataženou či jasnou oblohu bez patrného deště s reanalýzami Open-Meteo."""

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import csv
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

if __package__:
    from .zdroje import Zdroj, zapis_json
else:
    from zdroje import Zdroj, zapis_json

API = "https://archive-api.open-meteo.com/v1/archive"
SLOUPCE = (
    "od_mistni",
    "do_mistni",
    "do_utc",
    "oblacnost_cerra_pct",
    "oblacnost_era5_pct",
    "srazky_cerra_mm",
    "srazky_era5_mm",
    "pocet_modelu",
    "oba_splnuji",
    "shoda",
)
HODINA = timedelta(hours=1)


def shoda(mereni, prah=80, jasno=False):
    """Počet úplných modelů, průchod obou přes práh a spojité pořadové skóre 0–1."""
    hodnoty, pruchody = [], []
    for mraky, srazky in mereni:
        if mraky is None or srazky is None:
            continue
        if not (0 <= mraky <= 100 and math.isfinite(srazky) and srazky >= 0):
            raise ValueError("Chybná oblačnost nebo srážky v datech.")
        podil = 100 - mraky if jasno else mraky
        pruchody.append(srazky == 0 and podil >= prah)
        hodnoty.append((podil / 100) * math.exp(-srazky / 0.5))
    oba = int(all(pruchody)) if len(hodnoty) == 2 else None
    return len(hodnoty), oba, round(min(hodnoty), 5) if hodnoty else None


def hodiny(data, zacatek, konec, okno, prah, jasno):
    """Vybere intervaly podle počátku v ČR. Počítá v UTC i při změně času."""
    zona = ZoneInfo("Europe/Prague")
    udaje = data.get("hourly", {})
    klice = ("cloud_cover_cerra", "cloud_cover_era5", "precipitation_cerra", "precipitation_era5")
    casy = udaje.get("time", [])
    if not casy or data.get("utc_offset_seconds") != 0:
        raise ValueError("Ve zdroji chybí časová osa v UTC.")
    if any(len(udaje.get(k, [])) != len(casy) for k in klice):
        raise ValueError("Chybí část časové řady modelů CERRA nebo ERA5.")
    for i, t in enumerate(casy):
        utc = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
        od = (utc - HODINA).astimezone(zona)
        if not (zacatek <= od.date() <= konec and okno[0] <= od.hour < okno[1]):
            continue
        c1, c2, p1, p2 = (udaje[k][i] for k in klice)
        vysledek = shoda([(c1, p1), (c2, p2)], prah, jasno)
        yield (
            od.isoformat(),
            utc.astimezone(zona).isoformat(),
            utc.isoformat(),
            c1,
            c2,
            p1,
            p2,
            *vysledek,
        )


def stahni(a):
    if not a.od <= a.do < a.od + timedelta(days=366):
        raise ValueError("Zvol postupné datumy v rozsahu nejvýše 366 dní včetně obou mezí.")
    if not 0 <= a.hodiny[0] < a.hodiny[1] <= 24 or not 0 <= a.prah <= 100:
        raise ValueError("Použij okno v rozmezí 0–24 hodin a práh 0–100 %.")
    if not (48 <= a.stred[0] <= 52 and 12 <= a.stred[1] <= 19):
        raise ValueError("Ověř zeměpisnou šířku a délku bodu v Česku.")
    if a.vystup.suffix.lower() != ".csv":
        raise ValueError("Výstupní soubor musí mít příponu .csv.")
    zdroj = Zdroj()
    data = zdroj.json(
        API,
        latitude=a.stred[0],
        longitude=a.stred[1],
        start_date=a.od - timedelta(days=1),
        end_date=a.do,
        hourly="cloud_cover,precipitation",
        models="cerra,era5",
        timezone="GMT",
    )
    radky = list(hodiny(data, a.od, a.do, a.hodiny, a.prah, a.jasno))
    if not radky:
        raise ValueError("Ve zvoleném intervalu nejsou žádné hodiny.")
    a.vystup.parent.mkdir(parents=True, exist_ok=True)
    with a.vystup.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([SLOUPCE, *radky])
    zapis_json(
        a.vystup.with_suffix(".csv.zdroje.json"),
        {
            "dotazy": zdroj.zaznamy,
            "hodiny": a.hodiny,
            "prah": a.prah,
            "jasno": a.jasno,
            "zona": "Europe/Prague",
            "zdroj": "Open-Meteo · CERRA a ERA5",
        },
    )
    zasahy = [r for r in radky if r[-2] == 1]
    uplne = sum(r[-3] == 2 for r in radky)
    dny = len({r[0][:10] for r in zasahy})
    print(
        f"Celkem {len(radky)} hodin, oba modely dostupné pro {uplne}. "
        f"Filtrem prošlo {len(zasahy)} hodin v {dny} dnech."
    )
    if uplne < len(radky):
        print("Chybějící údaje zůstaly prázdné. Skóre s jedním modelem posuzuj zvlášť.")
    print("Shoda počasí pouze zužuje výběr. Sama neurčí den ani minutu expozice.")


def hlavni():
    p = Prikaz(description=__doc__)
    p.add_argument(
        "--stred",
        nargs=2,
        type=float,
        required=True,
        metavar=("LAT", "LON"),
        help="zeměpisná šířka a délka ve stupních WGS 84",
    )
    p.add_argument(
        "--od", type=date.fromisoformat, required=True, metavar="RRRR-MM-DD", help="první den v ČR"
    )
    p.add_argument(
        "--do",
        type=date.fromisoformat,
        required=True,
        metavar="RRRR-MM-DD",
        help="poslední den v ČR včetně",
    )
    p.add_argument(
        "--hodiny",
        nargs=2,
        type=int,
        default=[8, 18],
        metavar=("OD", "DO"),
        help="místní čas začátku a konce okna, výchozí 8 18",
    )
    p.add_argument(
        "--oblacnost",
        "--prah",
        dest="prah",
        type=float,
        default=80,
        help="minimální podíl odpovídající oblohy v procentech, výchozí 80",
    )
    p.add_argument(
        "--jasno", action="store_true", help="hodnoť podíl jasné oblohy místo oblačnosti"
    )
    p.add_argument("-o", "--vystup", type=Path, required=True, help="výsledek v CSV")
    try:
        stahni(p.parse_args())
    except ZoneInfoNotFoundError:
        p.exit(1, "Chybí časové pásmo Europe/Prague. Nainstaluj balíček tzdata.\n")
    except (ValueError, OSError) as chyba:
        p.exit(1, f"Chyba při porovnání počasí – {chyba}\n")


if __name__ == "__main__":
    hlavni()
