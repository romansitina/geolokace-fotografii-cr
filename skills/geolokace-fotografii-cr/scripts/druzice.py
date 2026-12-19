#!/usr/bin/env python3
"""Družicové výřezy, vegetační index NDVI a opakovaný červený odstín polí."""
from __future__ import annotations

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import csv
import hashlib
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image
from scipy import ndimage as nd

API = "https://planetarycomputer.microsoft.com/api/data/v1/item/bbox"


def hledej(druzice, bbox, od, do, vystup):
    """První stránka vyhledávání. Při delším časovém období rozděl dotaz."""
    if od > do:
        raise ValueError("Počáteční den nesmí být za koncovým dnem.")
    z, j, v, s = bbox
    if not (-180 <= z < v <= 180 and -90 <= j < s <= 90):
        raise ValueError("Chybný rozsah WGS 84.")
    sada = "sentinel-2-l2a" if druzice == "sentinel" else "landsat-c2-l2"
    url = "https://planetarycomputer.microsoft.com/api/stac/v1/search?" + urlencode({
        "collections": sada, "bbox": ",".join(map(str, bbox)),
        "datetime": f"{od}T00:00:00Z/{do}T23:59:59Z", "limit": 200,
        "fields": "id,properties.datetime,properties.eo:cloud_cover"
    }, safe=",:/")
    with urlopen(Request(url, headers={"User-Agent": "GeolokaceFotografiiCR/1.0 (GIS)"}),
                 timeout=60) as odpoved:
        data = json.load(odpoved)
    vystup.parent.mkdir(parents=True, exist_ok=True)
    with vystup.open("w", newline="", encoding="utf-8") as f:
        pis = csv.writer(f)
        pis.writerow(["datum", "item", "oblacnost_pct", "dotaz"])
        for radek in data["features"]:
            p = radek["properties"]
            pis.writerow([p["datetime"][:10], radek["id"], p.get("eo:cloud_cover"), url])
    print(f"Uložených položek {len(data['features'])}.")
    if len(data["features"]) >= 200 or any(odkaz["rel"] == "next" for odkaz in data.get("links", [])):
        print("Výběr může být neúplný. Rozděl období na kratší úseky.")


def odkazy(item, bbox, rozmer):
    """WGS 84, souřadnice okrajů v pořadí západ, jih, východ, sever."""
    z, j, v, s = bbox
    if not (-180 <= z < v <= 180 and -90 <= j < s <= 90):
        raise ValueError("Chybný rozsah WGS 84.")
    if min(rozmer) < 1:
        raise ValueError("Rozměry výřezu musí být kladné.")
    if item.startswith("S2"):
        sada, pasma, kvalita = "sentinel-2-l2a", ["B04", "B08"], "SCL"
        barvy = {"assets": "visual"}
    elif item.startswith(("LC08_", "LC09_", "LE07_", "LT05_", "LT04_")):
        sada, pasma, kvalita = "landsat-c2-l2", ["red", "nir08"], "qa_pixel"
        barvy = {"assets": ["red", "green", "blue"], "rescale": "7273,18600"}
    else:
        raise ValueError("Očekávám ID položky Sentinel-2 L2A nebo Landsat Collection 2 Level-2.")
    zaklad = API + "/" + ",".join(map(str, bbox)) + f"/{rozmer[0]}x{rozmer[1]}"
    def url(pripona, **parametry):
        dotaz = {"collection": sada, "item": item, **parametry}
        return zaklad + pripona + "?" + urlencode(dotaz, doseq=True, safe=",")
    return {
        "pasma.tif": url(".tif", resampling="bilinear", assets=pasma),
        "maska.tif": url(".tif", assets=kvalita),
        "barvy.png": url(".png", resampling="bilinear", **barvy)
    }


def stahni(item, bbox, rozmer, vystup):
    adresy = odkazy(item, bbox, rozmer)
    vystup.mkdir(exist_ok=True, parents=True)
    metadata = dict(item=item, bbox=bbox, rozmer=rozmer, url=adresy, sha256={})
    for jmeno, url in adresy.items():
        pozadavek = Request(url, headers={"User-Agent": "GeolokaceFotografiiCR/1.0 (GIS)"})
        with urlopen(pozadavek, timeout=90) as odpoved:
            obsah = odpoved.read()
        zacatek = (b"II", b"MM") if jmeno.endswith(".tif") else (b"\x89PNG",)
        if not obsah.startswith(zacatek):
            raise ValueError(f"Odpověď pro {jmeno} nemá očekávaný formát. Ověř item a rozsah.")
        (vystup / jmeno).write_bytes(obsah)
        metadata["sha256"][jmeno] = hashlib.sha256(obsah).hexdigest()
    (vystup / "zdroj.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Výřez a odkazy uloženy do {vystup}.")


def ndvi(r, n, qa, druzice, posun=None):
    """Červené a blízké infračervené pásmo v původních digitálních hodnotách."""
    if r.shape != n.shape or r.shape != qa.shape or r.ndim != 2:
        raise ValueError("Pásma i maska musí být dvourozměrné a ve stejné mřížce.")
    if not np.issubdtype(qa.dtype, np.integer):
        raise ValueError("Maska kvality musí mít celočíselný datový typ.")
    platne = (r > 0) & (n > 0) & np.isfinite(r) & np.isfinite(n)
    r, n = r.astype("f4"), n.astype("f4")
    if druzice == "sentinel":
        if posun is None or not np.isfinite(posun):
            raise ValueError("Uveď --posun v digitálních jednotkách podle metadat Sentinel-2.")
        r, n = (r + posun)*0.0001, (n + posun)*0.0001
        platne &= np.isin(qa, [4, 5])
    elif druzice == "landsat":
        if posun is not None:
            raise ValueError("Pro Landsat se přepočet provádí automaticky. Vynech --posun.")
        r, n = r*0.0000275 - 0.2, n*0.0000275 - 0.2
        platne &= (qa & 63) == 0
    else:
        raise ValueError("Neznámá družice.")
    platne &= (n + r > .001) & (n >= 0) & (r >= 0)
    vysledek = np.full(r.shape, np.nan, dtype="f4")
    np.divide(n-r, n+r, out=vysledek, where=platne)
    return vysledek


def vegetace(pasma, maska, druzice, posun, vystup):
    if pasma.suffix.lower() == ".npz":
        if maska:
            raise ValueError("V NPZ musí být i pole qa. Samostatnou masku vynech.")
        with np.load(pasma, allow_pickle=False) as data:
            index = ndvi(data["red"], data["nir"], data["qa"], druzice, posun)
    else:
        if not maska:
            raise ValueError("Zadej také cestu k masce kvality TIFF.")
        try:
            import rasterio
        except ImportError as exc:
            raise ValueError("Pro čtení GeoTIFF nainstaluj rasterio nebo použij NPZ.") from exc
        with rasterio.open(pasma) as a, rasterio.open(maska) as b:
            if a.crs != b.crs or not a.transform.almost_equals(b.transform):
                raise ValueError("Výřez a maska mají různou georeferenci.")
            if a.count < 2:
                raise ValueError("V TIFF chybí druhé pásmo.")
            index = ndvi(a.read(1), a.read(2), b.read(1), druzice, posun)
            index[(a.dataset_mask() == 0) | (b.dataset_mask() == 0)] = np.nan
    ok = np.isfinite(index)
    uloz(vystup, ndvi=index, platne=ok)
    median = f"{np.nanmedian(index):.3f}" if ok.any() else "nelze určit"
    print(f"Použitelná plocha {100*ok.mean():.1f} %, medián NDVI {median}.")


def ornice(rgb, regionalni=False):
    """Index z osmibitových vizuálních dat, nikoli ze surové odrazivosti."""
    data = rgb[:, :, :3].astype("f4")
    if regionalni:
        data = nd.uniform_filter(data, size=(2, 2, 1))
    r, g, b = data.transpose(2, 0, 1)
    cervene = (r > 82) & (r < 237) & (b > 20) & (b < g+4) & (r > g+9)
    index = (r - g - .70*np.abs(g-b))*180/(130 + .3*r)
    zelena = np.minimum(g-r, 2*(g-b)).clip(0, 50)
    ok = (g > 15) & (g < 235)
    if rgb.shape[-1] == 4:
        ok &= rgb[:, :, 3] > 0
    return np.where(cervene & ok, index.clip(0, 70), 0), np.where(ok, zelena, 0), ok


def sluc(snimky, regionalni=False):
    """Po jednom dni aktualizuj tři maxima v každém pixelu bez uchování celé řady."""
    datumy = sorted(snimky)
    if len(datumy) < (3 if regionalni else 2):
        raise ValueError("Málo různých dnů. Zadej alespoň dva, v regionálním režimu tři.")
    velikost = None
    for datum in datumy:
        den, videt = 0, False
        for cesta in snimky[datum]:
            with Image.open(cesta) as im:
                if velikost is None:
                    velikost = im.size
                    tvar = (im.height, im.width)
                    prvni, druha, treti, zelena = np.zeros((4, *tvar), dtype="f4")
                    dny = np.zeros(tvar, dtype="uint16")
                if im.size != velikost:
                    raise ValueError("Snímky musí mít shodný výřez a rozlišení.")
                r, g, ok = ornice(np.asarray(im.convert("RGBA")), regionalni)
            den, videt = np.maximum(den, r), np.logical_or(videt, ok)
            np.maximum(zelena, g, out=zelena)
        dny += videt
        for stupen in (prvni, druha, treti):
            mensi = np.minimum(stupen, den)
            np.maximum(stupen, den, out=stupen)
            den = mensi
    zaklad = (druha+treti)/2 if regionalni else druha
    vaha = .75+.25*np.minimum(zelena/10, 1) if regionalni else 1
    skore = np.where(dny >= (3 if regionalni else 2), zaklad*vaha, np.nan)
    return dict(skore=skore, dny=dny, druha=druha, treti=treti, zelena=zelena)


def zohledni(skore, podklady, regionalni):
    """Volitelné masky musí být předem zarovnané na stejnou metrickou mřížku."""
    def pole(k):
        a = podklady[k]
        if a.shape != skore.shape:
            raise ValueError(f"Pole {k} nemá rozměry mřížky snímků.")
        return a
    if "adresy" in podklady:
        skore[nd.maximum_filter(pole("adresy") > 0, 5 if regionalni else 3)] = 0
    if not regionalni and "worldcover" in podklady:
        wc = pole("worldcover")
        skore[wc != 40] = 0
        for trida, cil in ((10, .15), (30, .13)):
            podil = nd.uniform_filter((wc == trida).astype("f4"), 25)
            skore *= np.minimum(1, podil/cil)
    if not regionalni and "z" in podklady:
        z = pole("z").astype(float)
        platne = np.isfinite(z) & (z > 0)
        z[~platne] = 0
        vaha = nd.uniform_filter(platne.astype(float), 25).clip(.01)
        prumer = nd.uniform_filter(z, 25)/vaha
        sd = np.sqrt((nd.uniform_filter(z*z, 25)/vaha-prumer**2).clip(0))
        skore *= np.interp(sd, [0, 7, 16, 50, 100], [0, .3, 1, 1, .3])
        skore[~platne] = np.nan


def agreguj(skore, regionalni):
    """Stejně velké čtverce. Neúplný jižní a východní okraj je vynechán."""
    krok, pocet, sigma = (25, 26, 1.4) if regionalni else (10, 5, 2.1)
    h, w = (velikost // krok for velikost in skore.shape)
    if not h or not w:
        raise ValueError("Na souhrn nestačí rozměry mřížky.")
    a = skore[:h*krok, :w*krok].reshape(h, krok, w, krok).transpose(0, 2, 1, 3)
    a = np.nan_to_num(a.reshape(h, w, -1), nan=0.)
    surove = np.partition(a, -pocet, axis=2)[:, :, -pocet:].mean(axis=2)
    return dict(souhrn=surove, vyhlazene=nd.gaussian_filter(surove, sigma))


def puda(tabulka, vystup, regionalni, podklady, souhrn):
    snimky = {}
    with tabulka.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            den = date.fromisoformat(r["datum"])
            snimky.setdefault(den, []).append(tabulka.parent / r["soubor"])
    vysledek = sluc(snimky, regionalni)
    if podklady:
        with np.load(podklady, allow_pickle=False) as data:
            zohledni(vysledek["skore"], data, regionalni)
    if souhrn:
        vysledek.update(agreguj(vysledek["skore"], regionalni))
    uloz(vystup, **vysledek)
    print(f"Počet různých dnů {len(snimky)}, podíl pokrytých buněk "
          f"{100*np.isfinite(vysledek['skore']).mean():.1f} %.")


def uloz(cesta, **data):
    cesta.parent.mkdir(parents=True, exist_ok=True)
    with cesta.open("wb") as f:
        np.savez_compressed(f, **data)


def hlavni():
    p = Prikaz(description=__doc__)
    prikazy = p.add_subparsers(title="Operace", required=True)
    h = prikazy.add_parser("hledej", help="Najít ID položek v katalogu STAC")
    h.add_argument("--druzice", choices=["sentinel", "landsat"], required=True)
    h.add_argument("--bbox", nargs=4, type=float, required=True, metavar=("Z", "J", "V", "S"))
    h.add_argument("--od", type=date.fromisoformat, required=True, metavar="RRRR-MM-DD")
    h.add_argument("--do", type=date.fromisoformat, required=True, metavar="RRRR-MM-DD")
    h.add_argument("-o", "--vystup", type=Path, required=True, help="Seznam položek CSV")
    h.set_defaults(funkce=hledej)
    s = prikazy.add_parser("stahni", help="Výřez jedné položky z Microsoft Planetary Computer")
    s.add_argument("item", help="Přesné ID ze STAC")
    s.add_argument("--bbox", nargs=4, type=float, required=True, metavar=("Z", "J", "V", "S"))
    s.add_argument("--rozmer", nargs=2, type=int, default=(180, 180), metavar=("SIRKA", "VYSKA"))
    s.set_defaults(funkce=stahni)
    v = prikazy.add_parser("ndvi", help="Vegetace včetně masky použitelnosti")
    v.add_argument("pasma", type=Path, help="TIFF se dvěma pásmy nebo NPZ s poli red, nir, qa")
    v.add_argument("maska", type=Path, nargs="?", help="TIFF s maskou kvality")
    v.add_argument("--druzice", choices=["sentinel", "landsat"], required=True)
    v.add_argument("--posun", type=float, help="Přičítaný posun v digitálních jednotkách Sentinel-2")
    v.set_defaults(funkce=vegetace)
    r = prikazy.add_parser("puda", help="Opakovaná červená barva na zarovnaných snímcích")
    r.add_argument("tabulka", type=Path, help="CSV se sloupci datum,soubor")
    r.add_argument("--regionalni", action="store_true", help="Zohlednit další den a zelenání")
    r.add_argument("--souhrn", action="store_true", help="Agregovat a vyhladit po čtvercích")
    r.add_argument("--podklady", type=Path, help="Zarovnaný NPZ s poli adresy, worldcover nebo z")
    r.set_defaults(funkce=puda)
    for prikaz in (s, v, r):
        prikaz.add_argument("-o", "--vystup", type=Path, required=True, help="Složka pro stažení, jinak soubor NPZ")
    parametry = vars(p.parse_args())
    try:
        funkce = parametry.pop("funkce")
        funkce(**parametry)
    except (OSError, KeyError, ValueError, csv.Error) as chyba:
        p.error(f"Nelze zpracovat výřez. {chyba}")


if __name__ == "__main__":
    hlavni()
