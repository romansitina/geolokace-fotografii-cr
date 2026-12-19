"""Malé výřezy z veřejných služeb ČÚZK, ŘSD a CENIA. Popis viz references/zdroje.md."""

from __future__ import annotations

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import hashlib
import io
import json
import math
import re
import shutil
import ssl
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image, UnidentifiedImageError
from pyproj import Transformer

AGS = "https://ags.cuzk.gov.cz"
RSD = "https://geoportal.rsd.cz/arcgis/rest/services"
VEKTORY = {
    "zabaged": f"{AGS}/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer",
    "ruian": f"{AGS}/arcgis/rest/services/RUIAN/MapServer",
    "metadata": f"{AGS}/arcgis/rest/services/Metadata/MapServer",
    "rsd": f"{RSD}/DZ/SDZ_app/MapServer",
    "uls": f"{RSD}/PrezentaceULS/MapServer",
}
ARCHIV = "https://geoportal.cuzk.gov.cz/WMS_ORTOFOTO_ARCHIV/WMService.aspx"
CENIA = {
    "historicke": ("ortofotomapa_historicka", "orto"),
    "ii": ("II_vojenske_mapovani", "II_vojenske_mapovani"),
    "iii": ("III_vojenske_mapovani", "III_vojenske_mapovani"),
}
ROZMER_DLAZDICE = 2000


class Zdroj:
    """Sériové dotazy. Pro reprodukci ukládá adresy a otisky původních odpovědí."""

    def __init__(self):
        self.zaznamy = []

    def data(self, adresa, **parametry):
        url = adresa + "?" + urlencode(parametry, safe=",:/")
        dotaz = Request(url, headers={"User-Agent": "GeolokaceFotografiiCR/1.0 (GIS)"})
        for pokus in range(3):
            try:
                with urlopen(dotaz, timeout=60) as odpoved:
                    telo = odpoved.read()
                break
            except HTTPError as chyba:
                if chyba.code not in (502, 503, 504) or pokus == 2:
                    raise
                time.sleep(2**pokus)
            except URLError as chyba:
                # Některé instalace Pythonu nemají stejná kořenová CA jako operační systém.
                # Pouze pro ŘSD zkus ověřit certifikát znovu pomocí systémového curl.
                curl = shutil.which("curl")
                if not (
                    curl
                    and url.startswith(RSD + "/")
                    and isinstance(chyba.reason, ssl.SSLCertVerificationError)
                ):
                    raise
                odpoved = subprocess.run(
                    [curl, "-q", "--fail", "--silent", "--show-error", "--max-time", "60", url],
                    stdout=subprocess.PIPE,
                    check=False,
                )
                if odpoved.returncode:
                    raise
                telo = odpoved.stdout
                break
        self.zaznamy.append(
            {
                "url": url,
                "cas_utc": datetime.now(timezone.utc).isoformat(),
                "sha256": hashlib.sha256(telo).hexdigest(),
            }
        )
        if telo.startswith(b"%PDF"):
            raise ValueError(
                f"{adresa} vrací PDF. Ověř dostupnost služby a podmínky poskytovatele."
            )
        return telo

    def json(self, adresa, **parametry):
        try:
            vysledek = json.loads(self.data(adresa, **parametry))
        except (json.JSONDecodeError, UnicodeDecodeError) as chyba:
            raise ValueError(f"{adresa} nevrátila platný JSON.") from chyba
        if "error" in vysledek:
            raise ValueError(f"{adresa} vrátila chybu {vysledek['error']}")
        return vysledek


def rozsah(stred, sirka):
    """Čtverec v metrech v pořadí západ, jih, východ, sever (EPSG:5514)."""
    x, y = stred
    if not (-910000 < x < -420000 and -1230000 < y < -930000):
        raise ValueError("Střed mimo rozsah ČR. Zkontroluj pořadí a znaménka souřadnic.")
    if not 0 < sirka <= 100000:
        raise ValueError("Zvol výřez o straně nad 0 a nejvýše 100 000 m.")
    r = sirka / 2
    return x - r, y - r, x + r, y + r


def bbox(meze):
    return ",".join(f"{n:.6f}" for n in meze)


def zkrat_souradnice(souradnice):
    """Odstraní dodatečné osy Z a M. ŘSD může vracet i [délka, šířka, 0, null]."""
    if not souradnice:
        return
    if isinstance(souradnice[0], list):
        for v in souradnice:
            zkrat_souradnice(v)
    else:
        del souradnice[2:]


def kod_znacky(kod):
    """Sjednotí například varianty E 6, E6 a E06."""
    return re.sub(r"^([A-Z]+)0+(?=[0-9])", r"\1", "".join((kod or "").upper().split()))


def vyber_znacky(prvky, kody):
    hledane = {kod_znacky(k) for k in kody}
    return [
        p
        for p in prvky
        if hledane <= {kod_znacky(z.get("nazev")) for z in p["properties"]["znacky"]}
    ]


def pripoj_znacky(zdroj, prvky):
    """Připojí všechny hlavní i dodatkové značky u vybraných stanovišť ŘSD."""
    url = VEKTORY["rsd"] + "/2/query"
    klice = sorted({p["properties"]["ID_STAN"] for p in prvky if p["properties"].get("ID_STAN")})
    tabulky = {k: [] for k in klice}
    for i in range(0, len(klice), 50):
        hodnoty = ",".join("'" + k.replace("'", "''") + "'" for k in klice[i : i + 50])
        posun = 0
        while True:
            d = zdroj.json(
                url,
                f="json",
                where=f"ID_ZNACENI IN ({hodnoty})",
                outFields="ID_ZNACENI,nazev,porcislo,cislo_stan,DATUM_SBER,TEXT_ZNAC",
                orderByFields="OBJECTID",
                resultOffset=posun,
                resultRecordCount=1000,
            )
            radky = d.get("features")
            if not isinstance(radky, list):
                raise TypeError("Služba ŘSD nevrátila seznam dopravních značek.")
            for radek in radky:
                znacka = radek["attributes"]
                tabulky[znacka["ID_ZNACENI"]].append(znacka)
            if not d.get("exceededTransferLimit"):
                break
            posun += len(radky)
            if not radky or posun > 10000:
                raise ValueError("Neúplná odpověď tabulky ŘSD, zmenši oblast.")
    for p in prvky:
        vlastnosti = p["properties"]
        seznam = tabulky.get(vlastnosti.get("ID_STAN"), [])
        vlastnosti["znacky"] = sorted(seznam, key=lambda x: x.get("porcislo") or 0)


def objekty(zdroj, sada, vrstva, meze, filtr="1=1", stranka=1000, limit=50000):
    """Čte celé geometrie zasahující do oblasti ve WGS 84, přesně jednou podle OID."""
    if not (1 <= stranka <= 2000 and limit >= 1 and vrstva >= 0):
        raise ValueError("Zvol stránku 1–2000, kladný limit a nezápornou vrstvu.")
    url = f"{VEKTORY[sada]}/{vrstva}"
    if sada == "rsd" and vrstva == 2:
        raise ValueError("Pro připojení tabulky 2 k bodům použij objekty rsd 0 --znacky.")
    popis = zdroj.json(url, f="json")
    oid = next(
        (f["name"] for f in popis.get("fields", []) if f["type"] == "esriFieldTypeOID"), None
    )
    if not oid or not popis.get("advancedQueryCapabilities", {}).get("supportsPagination"):
        raise ValueError("Vrstva nepodporuje stabilní stránkování podle identifikátoru.")
    print(f"{sada} {vrstva} · {popis['name']}", file=sys.stderr)
    velikost = min(stranka, popis.get("maxRecordCount", stranka))
    prvky, hotove = [], set()
    while True:
        vysledek = zdroj.json(
            url + "/query",
            f="geojson",
            where=filtr,
            outFields="*",
            returnGeometry="true",
            geometryType="esriGeometryEnvelope",
            geometry=bbox(meze),
            inSR=5514,
            outSR=4326,
            spatialRel="esriSpatialRelIntersects",
            orderByFields=oid,
            resultOffset=len(prvky),
            resultRecordCount=velikost,
        )
        radky = vysledek.get("features")
        if not isinstance(radky, list):
            raise TypeError("Služba nevrátila seznam prvků GeoJSON.")
        for prvek in radky:
            klic = prvek.get("id", prvek.get("properties", {}).get(oid))
            if klic is None or klic in hotove:
                raise ValueError("Chybí nebo se opakuje identifikátor objektu. Zmenši výřez.")
            geometrie = prvek.get("geometry")
            if geometrie:
                zkrat_souradnice(geometrie.get("coordinates", []))
            hotove.add(klic)
            prvky.append(prvek)
        if len(prvky) > limit:
            raise ValueError("Překročen limit prvků. Zuž filtr nebo změň --limit.")
        dalsi = vysledek.get(
            "exceededTransferLimit", vysledek.get("properties", {}).get("exceededTransferLimit")
        )
        if dalsi is False or (dalsi is None and len(radky) < velikost):
            break
        if not radky:
            raise ValueError("Prázdná mezistránka. Výsledek nemusí být úplný, zmenši výřez.")
    return {"type": "FeatureCollection", "features": prvky}


def obrazek(zdroj, typ, okraje, w, h, rok=None):
    """Stáhne jednu dlaždici ve výstupní mřížce, bez vlastního převzorkování."""
    bb = bbox(okraje)
    dotaz = {"f": "image", "bbox": bb, "bboxSR": 5514, "imageSR": 5514, "size": f"{w},{h}"}
    if typ in ("dmr5g", "dmp1g", "dmp"):
        url = f"{AGS}/arcgis2/rest/services/{typ}/ImageServer/exportImage"
        dotaz.update(format="tiff", pixelType="F32", interpolation="RSP_BilinearInterpolation")
    elif typ in CENIA:
        sada, vrstva = CENIA[typ]
        url = f"https://gis.cenia.cz/mapcache/{sada}/wms"
        dotaz = {
            "SERVICE": "WMS",
            "VERSION": "1.1.1",
            "REQUEST": "GetMap",
            "LAYERS": vrstva,
            "SRS": "EPSG:5514",
            "BBOX": bb,
            "WIDTH": w,
            "HEIGHT": h,
            "FORMAT": "image/jpeg",
            "STYLES": "",
        }
    elif typ == "ortofoto" and rok is not None:
        url = ARCHIV
        dotaz = {
            "SERVICE": "WMS",
            "VERSION": "1.3.0",
            "REQUEST": "GetMap",
            "LAYERS": rok,
            "CRS": "EPSG:5514",
            "BBOX": bb,
            "WIDTH": w,
            "HEIGHT": h,
            "FORMAT": "image/jpeg",
            "STYLES": "",
        }
    elif typ == "ortofoto":
        url = f"{AGS}/arcgis1/rest/services/ORTOFOTO/MapServer/export"
        dotaz.update(format="jpg")
    else:
        raise ValueError(f"Neznámá rastrová vrstva {typ}.")
    telo = zdroj.data(url, **dotaz)
    try:
        with Image.open(io.BytesIO(telo)) as obraz:
            if obraz.size != (w, h):
                raise ValueError(f"Vrstva {typ} vrátila jiný rozměr {obraz.size}.")
            if typ in CENIA or typ == "ortofoto":
                return np.array(obraz.convert("RGB"))
            if obraz.mode != "F":
                raise ValueError(f"Vrstva {typ} neobsahuje skutečné hodnoty F32.")
            z = np.array(obraz, dtype=np.float32)
            prazdno = obraz.tag_v2.get(42113)
            if prazdno is not None:
                z[z == float(prazdno)] = np.nan
            z[~np.isfinite(z) | (z < 50) | (z > 2000)] = np.nan
            return z
    except UnidentifiedImageError as chyba:
        raise ValueError(f"Vrstva {typ} nevrátila rastr. Ověř dostupnost včetně roku.") from chyba


def rastr(zdroj, typ, meze, krok, rok=None):
    """Spojí dílčí výřezy. Jeden krok odpovídá jedné buňce ve směru obou os."""
    x0, y1, x1, y0 = meze
    if not math.isfinite(krok) or krok <= 0 or not 1 <= (x1 - x0) / krok <= 8000.000001:
        raise ValueError("Zvol kladný krok a rozměr mřížky 1–8000 pixelů na stranu.")
    n = round((x1 - x0) / krok)
    if abs(n * krok - (x1 - x0)) > 1e-6 or abs(n * krok - (y0 - y1)) > 1e-6:
        raise ValueError("Šířka výřezu musí být celočíselným násobkem kroku.")
    barevny = typ in CENIA or typ == "ortofoto"
    data = np.empty((n, n, 3), np.uint8) if barevny else np.empty((n, n), np.float32)
    for j in range(0, n, ROZMER_DLAZDICE):
        for i in range(0, n, ROZMER_DLAZDICE):
            w, h = min(n - i, ROZMER_DLAZDICE), min(n - j, ROZMER_DLAZDICE)
            okraje = x0 + i * krok, y0 - (j + h) * krok, x0 + (i + w) * krok, y0 - j * krok
            data[j : j + h, i : i + w] = obrazek(zdroj, typ, okraje, w, h, rok)
    if barevny:
        if np.max(data) - np.min(data) < 3:
            raise ValueError("Jednobarevný snímek. Pro zadané místo a rok patrně nejsou data.")
    else:
        chybi = 1 - np.count_nonzero(np.isfinite(data)) / data.size
        if chybi == 1:
            raise ValueError(f"{typ} neobsahuje platné výšky ve výřezu.")
        if chybi > 0:
            print(f"Pozor, {typ} má {chybi:.2%} chybějících výšek (NaN).", file=sys.stderr)
    return data


def zapis_json(cesta, objekt):
    cesta.write_text(
        json.dumps(objekt, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )


def spust(a):
    if a.stred is not None:
        prevod = Transformer.from_crs(4326, 5514, always_xy=True)
        stred = prevod.transform(a.stred[1], a.stred[0])
    else:
        stred = a.stred_jtsk
    meze = rozsah(stred, a.sirka)
    x0, _, _, y0 = meze
    soubor = a.vystup
    pripona = {"teren": ".npz", "objekty": ".geojson", "ortofoto": ".png"}[a.ukol]
    if soubor.suffix.lower() != pripona:
        raise ValueError(f"Výstupní soubor musí mít příponu {pripona}.")
    soubor.parent.mkdir(parents=True, exist_ok=True)
    zdroj = Zdroj()
    if a.ukol == "objekty":
        if (a.znacky or a.obsahuje) and (a.sada != "rsd" or a.vrstva != 0):
            raise ValueError("Volby --znacky a --obsahuje jsou určené výhradně pro objekty rsd 0.")
        kolekce = objekty(zdroj, a.sada, a.vrstva, meze, a.filtr, a.stranka, a.limit)
        if a.znacky or a.obsahuje:
            pripoj_znacky(zdroj, kolekce["features"])
        if a.obsahuje:
            kolekce["features"] = vyber_znacky(kolekce["features"], a.obsahuje)
        zapis_json(soubor, kolekce)
        print(f"Počet objektů {len(kolekce['features'])}.")
    elif a.ukol == "teren":
        vysky = {"z": rastr(zdroj, "dmr5g", meze, a.krok), "x0": x0, "y0": y0, "krok": a.krok}
        if a.povrch:
            vysky["povrch"] = rastr(zdroj, a.povrch, meze, a.krok)
        with soubor.open("wb") as f:
            np.savez_compressed(f, **vysky)
    else:
        rgb = rastr(zdroj, a.cenia or "ortofoto", meze, a.krok, a.rok)
        Image.fromarray(rgb).save(soubor)
        pgw = [a.krok, 0, 0, -a.krok, x0 + a.krok / 2, y0 - a.krok / 2]
        soubor.with_suffix(".pgw").write_text("".join(f"{v:.9f}\n" for v in pgw), encoding="ascii")
    zapis_json(
        soubor.with_suffix(soubor.suffix + ".zdroje.json"),
        {"bbox_5514": meze, "dotazy": zdroj.zaznamy, "obsahuje": getattr(a, "obsahuje", None)},
    )
    print(f"Uloženo do {soubor} včetně protokolu zdrojů.")


def hlavni():
    popis = Prikaz(description=__doc__)
    prikazy = popis.add_subparsers(dest="ukol", required=True, title="Operace")
    for prikaz, napoveda in (
        ("teren", "DMR 5G a volitelně DMP do NPZ"),
        ("objekty", "prvky v oblasti do GeoJSON ve WGS 84"),
        ("ortofoto", "letecký snímek nebo historická mapa do PNG a PGW"),
    ):
        p = prikazy.add_parser(prikaz, help=napoveda, description=napoveda)
        stred = p.add_mutually_exclusive_group(required=True)
        stred.add_argument(
            "--stred",
            nargs=2,
            type=float,
            metavar=("LAT", "LON"),
            help="zeměpisná šířka a délka ve stupních WGS 84",
        )
        stred.add_argument(
            "--stred-jtsk",
            nargs=2,
            type=float,
            metavar=("X", "Y"),
            help="východní a severní souřadnice v EPSG:5514, obě záporné",
        )
        p.add_argument("--sirka", type=float, required=True, help="strana čtverce v metrech")
        p.add_argument("-o", "--vystup", type=Path, required=True, help="cesta k výsledku")
        if prikaz == "objekty":
            p.add_argument(
                "sada", choices=VEKTORY, help="polohopis, územní registr, metadata nebo data ŘSD"
            )
            p.add_argument("vrstva", type=int, help="číslo vrstvy v katalogu služby")
            p.add_argument("--filtr", default="1=1", help="výraz where služby ArcGIS")
            p.add_argument("--znacky", action="store_true", help="u rsd 0 připojí tabulku 2")
            p.add_argument(
                "--obsahuje",
                nargs="+",
                metavar="KÓD",
                help="u rsd 0 připojí tabulku 2 a zachová místa se všemi kódy",
            )
            p.add_argument("--stranka", type=int, default=1000, help="prvků na stránku (1–2000)")
            p.add_argument("--limit", type=int, default=50000, help="nejvýše prvků celkem (50 000)")
        else:
            p.add_argument("--krok", required=True, type=float, help="velikost pixelu v metrech")
            if prikaz == "teren":
                p.add_argument("--povrch", choices=["dmp1g", "dmp"], help="přidá model povrchu")
            else:
                z = p.add_mutually_exclusive_group()
                z.add_argument("--rok", type=int, help="roční vrstva archivu ČÚZK, např. 2014")
                z.add_argument(
                    "--cenia", choices=CENIA, help="historické ortofoto či vojenské mapování"
                )
    try:
        spust(popis.parse_args())
    except (ValueError, TypeError, OSError, URLError) as chyba:
        popis.exit(1, f"Chyba při získání dat – {chyba}\n")


if __name__ == "__main__":
    hlavni()
