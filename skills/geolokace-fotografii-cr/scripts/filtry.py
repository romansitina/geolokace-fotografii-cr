"""Předvýběr stanovišť z mapových vztahů. Vstup GeoJSON ve WGS 84, výstup CSV v EPSG:5514."""

from __future__ import annotations

import argparse

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import csv
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely import Point, STRtree, box, force_2d, make_valid, transform
from shapely.errors import GEOSException
from shapely.geometry import shape

PREVOD = Transformer.from_crs(4326, 5514, always_xy=True)
TYPY = {
    "voda": {"Polygon"},
    "vedeni": {"LineString"},
    "stozary": {"Point"},
    "skaly": {"Point", "LineString", "Polygon"},
    "cesty": {"LineString"},
    "domy": {"Point", "Polygon"},
    "louky": {"Polygon"},
    "stromy": {"Point", "Polygon"},
    "pole": {"Polygon"},
    "silnice": {"LineString"},
    "znacky": {"Point"},
}


def casti(g):
    if hasattr(g, "geoms"):
        for cast in g.geoms:
            yield from casti(cast)
    elif not g.is_empty:
        yield g


def preved(g, transformator):
    """Souřadnice ve dvojicích X, Y pro rozhraní Shapely od verze 2.0."""

    def dvojice(xy):
        return np.column_stack(transformator.transform(xy[:, 0].tolist(), xy[:, 1].tolist()))

    return transform(g, dvojice)


def data(cesta):
    kolekce = json.loads(cesta.read_text(encoding="utf-8-sig"))
    if not isinstance(kolekce, dict) or not isinstance(kolekce.get("features"), list):
        raise TypeError(f"{cesta} musí obsahovat seznam prvků features.")
    if kolekce.get("exceededTransferLimit") or (kolekce.get("properties") or {}).get(
        "exceededTransferLimit"
    ):
        raise ValueError(f"{cesta} je neúplná. Stáhni menší výřez nebo sloučené stránky služby.")
    return kolekce


def stanoviste(cesty):
    """Identifikátory z předem vybrané tabulky dodatkových značek ŘSD."""
    ids = set()
    for cesta in cesty:
        for prvek in data(cesta)["features"]:
            atributy = prvek.get("attributes") or prvek.get("properties") or {}
            klic = atributy.get("ID_ZNACENI")
            if not klic:
                raise ValueError(f"V souboru {cesta} chybí ID_ZNACENI.")
            ids.add(klic)
    return ids


def nacti(cesty, druh, ids=None):
    """Sjednoť více souborů jednoho druhu a rozlož vícedílné geometrie."""
    geometrie = []
    for cesta in cesty:
        kolekce = data(cesta)
        esri = druh == "znacky" and kolekce.get("geometryType") == "esriGeometryPoint"
        if esri:
            if kolekce.get("spatialReference", {}).get("wkid") != 4326:
                raise ValueError(f"{cesta} musí obsahovat stanoviště s outSR=4326.")
        elif kolekce.get("type") != "FeatureCollection":
            raise ValueError(f"{cesta} musí obsahovat GeoJSON FeatureCollection.")
        for i, prvek in enumerate(kolekce["features"]):
            if not prvek.get("geometry"):
                continue
            if ids is not None:
                atributy = prvek.get("attributes") or prvek.get("properties") or {}
                if "ID_STAN" not in atributy:
                    raise ValueError(f"V souboru {cesta} chybí ID_STAN.")
                if atributy["ID_STAN"] not in ids:
                    continue
            geom = prvek["geometry"]
            g = Point(geom["x"], geom["y"]) if esri else force_2d(shape(geom))
            if g.is_empty:
                continue
            x, y, X, Y = g.bounds
            if not (10 < x <= X < 21 and 47 < y <= Y < 53):
                raise ValueError(
                    f"{cesta}, prvek {i} mimo ČR a okolí. Očekávám délku a šířku ve stupních."
                )
            g = preved(g, PREVOD)
            if not g.is_valid:
                g = make_valid(g)
            prvky = [c for c in casti(g) if c.geom_type in TYPY[druh]]
            if not prvky:
                raise ValueError(f"{cesta}, prvek {i} má pro vrstvu {druh} nevhodnou geometrii.")
            geometrie.extend(prvky)
    if not geometrie:
        raise ValueError(f"Vrstva {druh} neobsahuje použitelné prvky.")
    return STRtree(list(dict.fromkeys(geometrie)))


def pobliz(index, bod, r):
    # Obálka i přesný test fungují i na starších verzích GEOS bez predikátu dwithin.
    okno = box(bod.x - r, bod.y - r, bod.x + r, bod.y + r)
    for i in index.query(okno):
        g = index.geometries[i]
        if bod.distance(g) <= r:
            yield g


def nejblizsi(index, bod):
    return index.geometries[index.nearest(bod)]


def smer(a, b):
    return math.degrees(math.atan2(b.x - a.x, b.y - a.y)) % 360


def rozdil(a, b):
    return (a - b + 180) % 360 - 180


def posun(bod, azimut, vzdalenost):
    u = math.radians(azimut)
    return Point(bod.x + math.sin(u) * vzdalenost, bod.y + math.cos(u) * vzdalenost)


def tecna(linie, s, krok):
    p = linie.interpolate(max(0, s - krok))
    q = linie.interpolate(min(linie.length, s + krok))
    if p.distance(q) > 1e-6:
        yield smer(p, q)
        yield smer(q, p)


def vzorky(delka, krok):
    if delka / krok > 100000:
        raise ValueError("Příliš mnoho vzorků na jedné linii. Zvětši krok nebo zmenši oblast.")
    n = math.ceil(delka / krok)
    for i in range(n + 1):
        yield delka * i / max(n, 1)


@dataclass
class Navrh:
    bod: Point
    azimut: float
    cena: float
    cil: Point


def voda(a, vrstvy):
    """Pozorovatel stojí poblíž osy vedení a dívá se k vodě."""
    vedeni = vrstvy["vedeni"]
    if "stozary" in vrstvy:
        kotvy = ((p, nejblizsi(vedeni, p)) for p in vrstvy["stozary"].geometries)
    else:
        kotvy = ((l.interpolate(s), l) for l in vedeni.geometries for s in vzorky(l.length, a.krok))
    for p, linie in kotvy:
        if p.distance(linie) > a.odstup:
            continue
        for az in tecna(linie, linie.project(p), 25):
            bod = posun(p, az, -a.zpet)
            if nejblizsi(vrstvy["voda"], bod).covers(bod):
                continue
            for plocha in pobliz(vrstvy["voda"], bod, a.dosah):
                if plocha.area < a.plocha:
                    continue
                cil = plocha.representative_point()
                osa = smer(bod, cil) - a.posun
                odchylka = abs(rozdil(az, osa))
                if odchylka <= a.uhel:
                    yield Navrh(bod, osa, odchylka / 90 + bod.distance(plocha) / a.dosah, cil)


def skala(a, vrstvy):
    """Vzorkuj cestu v obou směrech a sleduj počet domů ve výhledu."""
    for cesta in vrstvy["cesty"].geometries:
        for s in vzorky(cesta.length, a.krok):
            bod = cesta.interpolate(s)
            d = bod.distance(nejblizsi(vrstvy["skaly"], bod))
            if d > a.odstup:
                continue
            domy = [g.representative_point() for g in pobliz(vrstvy["domy"], bod, a.dosah)]
            for az in tecna(cesta, s, 15):
                vyhled = []
                for cil in domy:
                    odch = abs(rozdil(smer(bod, cil) - a.posun, az))
                    if odch <= a.uhel and a.minimum <= bod.distance(cil) <= a.dosah:
                        vyhled.append((odch, cil))
                if len(vyhled) >= a.pocet:
                    chyba, cil = min(vyhled, key=lambda v: v[0])
                    yield Navrh(bod, az, d / a.odstup + chyba / 90 + 1 / len(vyhled), cil)


def louka(a, vrstvy):
    """Pravidelná síť v travních polygonech a směry ke stromům bez kontroly zákrytu."""
    # Odstup od pole stačí vyčíslit jednou pro každý strom v celé vrstvě.
    odstupy = {}
    for strom in vrstvy["stromy"].geometries:
        cil = strom.representative_point()
        od = 0
        if "pole" in vrstvy:
            od = min(
                (g.boundary.distance(cil) for g in pobliz(vrstvy["pole"], cil, a.odstup)),
                default=math.inf,
            )
        if od <= a.odstup:
            odstupy[cil] = od
    if not odstupy:
        return
    cile = STRtree(list(odstupy))
    stred = (a.minimum + a.dosah) / 2
    rozpocet = 0
    for travnik in vrstvy["louky"].geometries:
        x0, y0, x1, y1 = travnik.bounds
        if a.okno:
            x0, y0 = max(x0, a.okno[0]), max(y0, a.okno[1])
            x1, y1 = min(x1, a.okno[2]), min(y1, a.okno[3])
            if x0 >= x1 or y0 >= y1:
                continue
        xs = range(math.ceil(x0 / a.krok), math.floor(x1 / a.krok) + 1)
        ys = range(math.ceil(y0 / a.krok), math.floor(y1 / a.krok) + 1)
        rozpocet += len(xs) * len(ys)
        if rozpocet > 2_000_000:
            raise ValueError("Síť přesahuje dva miliony vzorků. Zvětši krok nebo rozděl výřez.")
        for x in xs:
            for y in ys:
                bod = Point(x * a.krok, y * a.krok)
                if not travnik.contains(bod):
                    continue
                for cil in pobliz(cile, bod, a.dosah):
                    d = bod.distance(cil)
                    if d < a.minimum:
                        continue
                    od = odstupy[cil]
                    yield Navrh(
                        bod,
                        smer(bod, cil) - a.posun,
                        abs(d - stred) / a.dosah + od / a.odstup,
                        cil,
                    )


def silnice(a, vrstvy):
    """Změř vzdálenost podél osy a stranu značky vůči směru jízdy."""
    for cil in vrstvy["znacky"].geometries:
        for osa in pobliz(vrstvy["silnice"], cil, a.odstup):
            s = osa.project(cil)
            pata = osa.interpolate(s)
            for znamenko, az in zip((1, -1), tecna(osa, s, 5)):
                strana = math.sin(math.radians(smer(pata, cil) - az)) * pata.distance(cil)
                if (a.strana == "prava" and strana <= 0) or (a.strana == "leva" and strana >= 0):
                    continue
                for delka in vzorky(a.dosah - a.minimum, a.krok):
                    pozice = s - znamenko * (delka + a.minimum)
                    if not 0 <= pozice <= osa.length:
                        continue
                    bod = osa.interpolate(pozice)
                    smery = tuple(tecna(osa, pozice, 5))
                    if smery:
                        smer_jizdy = smery[0 if znamenko == 1 else 1]
                        odch = abs(rozdil(smer(bod, cil) - a.posun, smer_jizdy))
                        if odch <= a.uhel:
                            yield Navrh(bod, smer_jizdy, odch / 90 + abs(strana) / a.odstup, cil)


def oddel(navrh, rozestup, limit):
    """Potlač blízké návrhy s podobným směrem. Nikdy nezaměňuj protilehlé směry."""
    sit = {}
    pocet = 0
    for v in sorted(navrh, key=lambda n: (n.cena, n.bod.x, n.bod.y, n.azimut)):
        i, j = math.floor(v.bod.x / rozestup), math.floor(v.bod.y / rozestup)
        if any(
            abs(rozdil(w.azimut, v.azimut)) < 25 and w.bod.distance(v.bod) < rozestup
            for x in range(i - 1, i + 2)
            for y in range(j - 1, j + 2)
            for w in sit.get((x, y), ())
        ):
            continue
        sit.setdefault((i, j), []).append(v)
        yield v
        pocet += 1
        if pocet >= limit:
            break


def vyber(a):
    if not all(
        math.isfinite(v) and v > 0 for v in (a.dosah, a.odstup, a.krok, a.rozestup, a.limit)
    ):
        raise ValueError("Vzdálenosti, kroky a limit musí být kladné.")
    if a.okno and (
        not all(math.isfinite(x) for x in a.okno)
        or a.okno[0] >= a.okno[2]
        or a.okno[1] >= a.okno[3]
    ):
        raise ValueError("Okno zadej v pořadí západ, jih, východ, sever.")
    if not (-180 <= a.posun <= 180 and 0 <= getattr(a, "uhel", 0) <= 180):
        raise ValueError("Posun musí být v rozmezí ±180° a úhlová tolerance od 0 do 180°.")
    if a.rezim == "voda":
        if not (
            math.isfinite(a.zpet) and a.zpet >= 0 and math.isfinite(a.plocha) and a.plocha >= 0
        ):
            raise ValueError("Ústup a plocha musí být nezáporné.")
    elif not 0 <= a.minimum <= a.dosah or (a.rezim == "skala" and a.pocet < 1):
        raise ValueError("Minimum musí být mezi nulou a dosahem a počet alespoň jedna.")
    ids = stanoviste(a.tabulky) if getattr(a, "tabulky", None) else None
    vrstvy = {
        k: nacti(v, k, ids if k == "znacky" else None)
        for k, v in vars(a).items()
        if k in TYPY and v
    }
    navrhy = []
    for v in a.funkce(a, vrstvy):
        if a.okno and not (a.okno[0] <= v.bod.x <= a.okno[2] and a.okno[1] <= v.bod.y <= a.okno[3]):
            continue
        navrhy.append(v)
        if len(navrhy) > 500000:
            raise ValueError("Přes půl milionu návrhů. Zmenši oblast nebo zvyš krok.")
    return list(oddel(navrhy, a.rozestup, a.limit))


def uloz(cesta, body):
    if cesta.suffix.lower() != ".csv":
        raise ValueError("Výstup musí mít příponu .csv.")
    cesta.parent.mkdir(parents=True, exist_ok=True)
    with cesta.open("w", encoding="utf-8", newline="") as f:
        z = csv.writer(f)
        z.writerow(("x", "y", "azimut", "cena", "vzdalenost_m"))
        for v in body:
            z.writerow(
                (
                    round(v.bod.x, 3),
                    round(v.bod.y, 3),
                    round(v.azimut % 360, 3) % 360,
                    round(v.cena, 5),
                    round(v.bod.distance(v.cil), 1),
                )
            )


class Napoveda(argparse.HelpFormatter):
    def _get_help_string(self, action):
        text = action.help or ""
        if not action.required and action.default not in (None, argparse.SUPPRESS):
            return text + " (výchozí %(default)s)"
        return text


def argumenty():
    p = Prikaz(description=__doc__, add_help=False)
    p.add_argument("-h", "--help", action="help", help="zobrazit nápovědu")
    p._optionals.title = "Volby"
    prikazy = p.add_subparsers(dest="rezim", required=True, title="Filtr")
    for funkce, popis, povinne, volitelne, krok, dosah, odstup, minimum in (
        (voda, "Voda a vedení", ("voda", "vedeni"), ("stozary",), 50, 1800, 30, None),
        (
            skala,
            "Skála u cesty nad zástavbou",
            ("skaly", "cesty", "domy"),
            (),
            12,
            180,
            20,
            25,
        ),
        (louka, "Louka a strom", ("louky", "stromy"), ("pole",), 30, 800, 50, 100),
        (silnice, "Silnice se značkou", ("silnice", "znacky"), (), 10, 100, 15, 15),
    ):
        q = prikazy.add_parser(
            funkce.__name__,
            help=popis,
            description=popis,
            formatter_class=Napoveda,
            add_help=False,
        )
        q.set_defaults(funkce=funkce)
        q._optionals.title = "Volby"
        q.add_argument("-h", "--help", action="help", help="zobrazit nápovědu")
        for k in povinne + volitelne:
            q.add_argument(
                "--" + k,
                nargs="+",
                required=k in povinne,
                type=Path,
                metavar="SOUBOR",
                help="GeoJSON nebo JSON stanovišť ŘSD ve WGS 84"
                if k == "znacky"
                else "GeoJSON ve WGS 84",
            )
        q.add_argument("-o", "--vystup", required=True, type=Path, help="výsledek CSV v EPSG:5514")
        q.add_argument("--krok", type=float, default=krok, help="vzorkovací krok v metrech")
        q.add_argument(
            "--dosah",
            type=float,
            default=dosah,
            help="největší vzdálenost k cíli v metrech",
        )
        q.add_argument(
            "--odstup",
            type=float,
            default=odstup,
            help="maximální příčná vzdálenost v metrech podle režimu",
        )
        q.add_argument(
            "--rozestup",
            type=float,
            default=krok,
            help="nejmenší rozestup podobných pohledů v metrech",
        )
        q.add_argument(
            "--posun",
            type=float,
            default=0,
            help="úhel cíle od osy záběru, doprava kladný",
        )
        if funkce != louka:
            q.add_argument(
                "--uhel",
                type=float,
                default=60,
                help="tolerance směru ve stupních u cesty, silnice a vedení",
            )
        q.add_argument("--limit", type=int, default=1000, help="nejvyšší počet řádků výstupu")
        q.add_argument(
            "--okno",
            nargs=4,
            type=float,
            metavar=("XMIN", "YMIN", "XMAX", "YMAX"),
            help="omez stanoviště na obdélník v EPSG:5514",
        )
        if minimum is not None:
            q.add_argument(
                "--minimum",
                type=float,
                default=minimum,
                help="nejmenší vzdálenost k cíli v metrech",
            )
        if funkce == voda:
            q.add_argument(
                "--zpet",
                type=float,
                default=60,
                help="ústup od stožáru podél osy v metrech",
            )
            q.add_argument("--plocha", type=float, default=0, help="nejmenší plocha vody v m²")
        if funkce == silnice:
            q.add_argument(
                "--tabulky",
                nargs="+",
                type=Path,
                metavar="SOUBOR",
                help="předem vybrané dodatkové značky ŘSD podle ID_ZNACENI",
            )
            q.add_argument(
                "--strana",
                choices=("prava", "leva", "obe"),
                default="obe",
                help="strana značky ve směru jízdy",
            )
        if funkce == skala:
            q.add_argument("--pocet", type=int, default=3, help="nejméně domů v úhlovém výseku")
    return p


def hlavni():
    p = argumenty()
    a = p.parse_args()
    try:
        body = vyber(a)
        uloz(a.vystup, body)
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        OverflowError,
        AttributeError,
        IndexError,
        GEOSException,
    ) as chyba:
        p.error(str(chyba))
    print(f"Uloženo {len(body)} návrhů do {a.vystup}.", file=sys.stderr)
    if not body:
        print(
            "Bez návrhů. Ověř vrstvy, zvětši dosah nebo uvolni podmínky.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    hlavni()
