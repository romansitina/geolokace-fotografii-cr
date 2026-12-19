"""Přeshraniční horizonty z místních dlaždic Copernicus DEM GLO-30 nebo GLO-90."""

from __future__ import annotations

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.ndimage import map_coordinates

DO_MAPY = Transformer.from_crs(4326, 5514, always_xy=True)
Z_MAPY = Transformer.from_crs(5514, 4326, always_xy=True)


def adresa(lat, lon, rozliseni):
    """Jméno COG obsahuje desetinásobek úhlového kroku ve vteřinách."""
    kod = {30: 10, 90: 30}[rozliseni]
    klic = f"Copernicus_DSM_COG_{kod}_N{lat:02d}_00_E{lon:03d}_00_DEM"
    return f"https://copernicus-dem-{rozliseni}m.s3.amazonaws.com/{klic}/{klic}.tif"


def vyrez(stred, sirka, krok):
    lat, lon = stred
    if not (47 < lat < 53 and 10 < lon < 21):
        raise ValueError("Střed musí ležet v Česku nebo jeho okolí. Zadej šířku, pak délku.")
    if not (0 < sirka <= 300000 and 0 < krok < sirka and sirka / krok <= 8000):
        raise ValueError("Zvol kladný krok, šířku nejvýše 300 km a 2 až 8000 buněk na stranu.")
    n = math.ceil(sirka / krok)
    x, y = DO_MAPY.transform(lon, lat)
    return x - n * krok / 2, y + n * krok / 2, n


def potrebne(x0, y0, n, krok, rozliseni):
    """Obálka se vzorkovanými hranami a rezervou pro interpolaci u hranice."""
    zapad, jih, vychod, sever = Z_MAPY.transform_bounds(
        x0, y0 - n * krok, x0 + n * krok, y0, densify_pts=101
    )
    rezerva = 1.6 * rozliseni / 108000
    return [
        (lat, lon, adresa(lat, lon, rozliseni))
        for lat in range(math.floor(jih - rezerva), math.ceil(sever + rezerva))
        for lon in range(math.floor(zapad - rezerva), math.ceil(vychod + rezerva))
    ]


def cesta_k_souboru(slozka, lat, lon, url, rozliseni):
    nazev = url.rsplit("/", 1)[1]
    kratce = ("hi_" if rozliseni == 30 else "") + f"{lat}_{lon}.tif"
    for cesta in (slozka / nazev, slozka / Path(nazev).stem / nazev, slozka / kratce):
        if cesta.is_file():
            return cesta
    raise FileNotFoundError(f"Ve složce {slozka} chybí {nazev}. Získej tuto dlaždici z {url}.")


def otisk(cesta):
    h = hashlib.sha256()
    with cesta.open("rb") as f:
        for blok in iter(lambda: f.read(1024 * 1024), b""):
            h.update(blok)
    return h.hexdigest()


def pridej(dem, hodnoty, vahy, x0, y0, krok):
    """Bilineární interpolace po pruzích včetně okrajů sousedních dlaždic."""
    t = dem.transform
    # ČÚZK a Copernicus používají různé výškové systémy. Měníme pouze X a Y.
    n = hodnoty.shape[0]
    vlevo, dole, vpravo, nahore = DO_MAPY.transform_bounds(*dem.bounds, densify_pts=101)
    okraj = math.ceil(300 / krok) + 1
    i0 = max(0, math.floor((vlevo - x0) / krok) - okraj)
    i1 = min(n, math.ceil((vpravo - x0) / krok) + okraj)
    j0 = max(0, math.floor((y0 - nahore) / krok) - okraj)
    j1 = min(n, math.ceil((y0 - dole) / krok) + okraj)
    if i0 >= i1 or j0 >= j1:
        return
    z = dem.read(1, masked=True).astype("float32").filled(np.nan)
    m = np.isfinite(z).astype("float32")
    z[m == 0] = 0
    for j in range(j0, j1, 128):
        r = slice(j, min(j + 128, j1))
        x, y = np.meshgrid(
            x0 + (np.arange(i0, i1) + 0.5) * krok, y0 - (np.arange(r.start, r.stop) + 0.5) * krok
        )
        lon, lat = Z_MAPY.transform(x, y)
        # Afinní transformace GeoTIFF udává vnější roh i u rastru PixelIsPoint.
        uv = ((lat - t.f) / t.e - 0.5, (lon - t.c) / t.a - 0.5)
        for src, dst in ((z, hodnoty), (m, vahy)):
            dst[r, i0:i1] += map_coordinates(src, uv, order=1, mode="grid-constant", cval=0)


def preved(slozka, vystup, stred, sirka, rozliseni, krok=None):
    try:
        import rasterio
    except ImportError as exc:
        raise ValueError(
            "Převod vyžaduje volitelný balíček rasterio. Použij python -m pip install rasterio."
        ) from exc
    if vystup.suffix.lower() != ".npz":
        raise ValueError("Výstupní soubor musí končit .npz.")
    if krok is None:
        krok = rozliseni
    x0, y0, n = vyrez(stred, sirka, krok)
    zaznamy = []
    z = np.zeros((n, n), "float32")
    vahy = np.zeros_like(z)
    for lat, lon, url in potrebne(x0, y0, n, krok, rozliseni):
        cesta = cesta_k_souboru(slozka, lat, lon, url, rozliseni)
        with rasterio.open(cesta) as dem:
            t = dem.transform
            if (
                dem.crs is None
                or dem.crs.to_epsg() != 4326
                or dem.count != 1
                or t.a <= 0
                or t.e >= 0
                or t.b != 0
                or t.d != 0
                or dem.height != 108000 // rozliseni
                or not math.isclose(t.a * dem.width, 1, abs_tol=1e-6)
                or not math.isclose(-t.e * dem.height, 1, abs_tol=1e-6)
                or abs(t.c - lon) > t.a
                or abs(t.f - lat - 1) > -t.e
            ):
                raise ValueError(
                    f"{cesta.name} neodpovídá očekávanému produktu GLO-{rozliseni}, poloze nebo souřadnicím."
                )
            pridej(dem, z, vahy, x0, y0, krok)
        zaznamy.append({"soubor": cesta.name, "sha256": otisk(cesta), "url_produktu": url})
    platne = vahy > 1e-5
    if not platne.any():
        raise ValueError("Ve výřezu nejsou platné výšky.")
    np.divide(z, vahy, out=z, where=platne)
    z[~platne] = np.nan
    vystup.parent.mkdir(parents=True, exist_ok=True)
    with vystup.open("wb") as f:
        np.savez_compressed(f, z=z, x0=x0, y0=y0, krok=krok)
    info = {
        "produkt": f"Copernicus DEM GLO-{rozliseni}",
        "typ": "model povrchu",
        "vysky": "EGM2008, bez převodu na Bpv",
        "bbox_5514": [x0, y0 - n * krok, x0 + n * krok, y0],
        "krok_m": krok,
        "chybejici_bunky": int((~platne).sum()),
        "dlazdice": zaznamy,
    }
    vystup.with_suffix(vystup.suffix + ".zdroje.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return info


def hlavni():
    p = Prikaz(description=__doc__)
    p.add_argument(
        "--stred",
        type=float,
        nargs=2,
        required=True,
        metavar=("LAT", "LON"),
        help="zeměpisná šířka a délka ve WGS 84",
    )
    p.add_argument(
        "--sirka",
        type=float,
        required=True,
        help="strana čtverce v metrech, zaokrouhlí se nahoru na celé buňky",
    )
    p.add_argument(
        "--rozliseni",
        type=int,
        choices=(30, 90),
        required=True,
        help="zdrojový produkt GLO-30 či GLO-90",
    )
    p.add_argument("--krok", type=float, help="výstupní krok v metrech, jinak podle produktu")
    v = p.add_mutually_exclusive_group(required=True)
    v.add_argument(
        "--adresy", action="store_true", help="pouze vypsat potřebné adresy AWS bez stahování"
    )
    v.add_argument("--slozka", type=Path, help="složka se staženými dlaždicemi TIFF")
    p.add_argument("-o", "--vystup", type=Path, help="výstupní soubor NPZ")
    a = p.parse_args()
    krok = a.rozliseni if a.krok is None else a.krok
    try:
        if a.adresy:
            if a.vystup is not None:
                p.error("Adresy se vypisují na standardní výstup, vynech -o.")
            for _, _, url in potrebne(*vyrez(a.stred, a.sirka, krok), krok, a.rozliseni):
                print(url)
            return
        if not a.vystup:
            p.error("Doplň výstup přes -o soubor.npz.")
        info = preved(a.slozka, a.vystup, a.stred, a.sirka, a.rozliseni, krok)
        print(
            f"Uložen model povrchu {a.vystup}. Chybějících buněk {info['chybejici_bunky']}. Výšky zůstávají v EGM2008."
        )
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    hlavni()
