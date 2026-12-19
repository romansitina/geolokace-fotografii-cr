#!/usr/bin/env python3
"""Srovnání fotografie a modelu v JPG, samostatném HTML a tiskové zprávě PDF."""
from __future__ import annotations

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import base64
import csv
import json
import math
import statistics
from html import escape
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont, ImageOps
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ASSETS = Path(__file__).resolve().parents[1] / "assets"
PISMA = {"text": "SourceSans3-Regular.ttf", "tucne": "SourceSans3-Semibold.ttf"}
INKOUST, ZELENA, SEDA, LINKA = "#152f32", "#006e64", "#476368", "#c8d8d6"
BARVY = (INKOUST, "#008477", "#b4531b")
S, V = A4
OKRAJ = 40
SIRKA = S - 2 * OKRAJ


def pismo(styl):
    return str(ASSETS / "pisma" / PISMA[styl])


def zapis_sablonu(cesta: Path):
    """Pracovní formulář bez údajů o konkrétním místě."""
    data = {
        "nazev": "Doplňte název lokality",
        "foto": "foto.jpg",
        "render": "render.png",
        "prekryv": "",
        "zaver": "Doplňte odhad polohy, přesnost a důvody pro výběr místa.",
        "mapa": "",
        "parametry": [],
        "legenda": "",
        "poznamka": "",
        "autorstvi": "Doplňte původ fotografie, modelu a licenci podkladů.",
        "rozbor": [
            ["Co se shoduje", "Doplňte ověřené znaky a způsob měření."],
            ["Co zůstává nejisté", "Popište rozpory a další možné lokality."]
        ],
        "zdroje": []
    }
    cesta.parent.mkdir(parents=True, exist_ok=True)
    with cesta.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def nacti_popis(cesta: Path):
    d = json.loads(cesta.read_text(encoding="utf-8-sig"))
    if not isinstance(d, dict):
        raise ValueError("Očekávám objekt JSON.")
    for k in ("nazev", "zaver", "foto", "render"):
        if not isinstance(d.get(k), str) or not d[k].strip():
            raise ValueError(f"Chybí neprázdný text v položce {k}.")
    for k in ("mapa", "prekryv", "legenda", "poznamka", "autorstvi"):
        if not isinstance(d.setdefault(k, ""), str):
            raise ValueError(f"Položka {k} musí obsahovat text.")
    for k in ("rozbor", "zdroje", "parametry"):
        rady = d.setdefault(k, [])
        if not isinstance(rady, list) or not all(
            isinstance(r, list) and len(r) == 2 and
            all(isinstance(s, str) and s.strip() for s in r) for r in rady
        ):
            raise ValueError(f"V položce {k} očekávám seznam dvojic textů.")
    for odkaz in [d["mapa"]] + [z[1] for z in d["zdroje"]]:
        if odkaz and (urlsplit(odkaz).scheme != "https" or not urlsplit(odkaz).hostname):
            raise ValueError("Odkazy musí mít tvar https://server/…")
    return d


def nacti_obrazky(d, slozka):
    obrazky = {}
    for nazev in ("foto", "render", "prekryv"):
        if not d[nazev]:
            continue
        with Image.open(slozka / d[nazev]) as im:
            obraz = ImageOps.exif_transpose(im).convert("RGBA")
            if obrazky and obraz.size != obrazky["foto"].size:
                raise ValueError(f"Obrázek {nazev} má jiné rozměry než fotografie.")
            pozadi = obrazky.get("foto") if nazev == "prekryv" else None
            cil = pozadi.copy() if pozadi else Image.new("RGB", obraz.size, "white")
            cil.paste(obraz, mask=obraz.getchannel("A"))
            obrazky[nazev] = cil
    return obrazky


def nacti_xy(cesta):
    """Přečti dvojici souřadnic ze skriptů obzor.py nebo teren.py."""
    body = {}
    with cesta.open(encoding="utf-8-sig", newline="") as f:
        csv_vstup = csv.DictReader(f)
        if not {"x", "y"}.issubset(csv_vstup.fieldnames or ()):
            raise ValueError(f"V souboru {cesta} očekávám sloupce x a y.")
        for r in csv_vstup:
            if not r["x"] or not r["y"]:
                continue
            x, y = float(r["x"]), float(r["y"])
            if x in body or not math.isfinite(x) or not math.isfinite(y):
                raise ValueError("CSV musí mít jedinečné číselné x a platné y.")
            body[x] = y
    return body


def nacti_profil(profil, slozka):
    """První řada je měření ve fotografii, další řady jsou projekce ve stejné stupnici."""
    if not isinstance(profil, dict):
        raise ValueError("Pro graf zadej objekt s cestami k CSV.")
    if "foto" in profil and "model" in profil:
        foto = nacti_xy(slozka / profil["foto"])
        model = nacti_xy(slozka / profil["model"])
        nazvy = ("Fotografie", "Model povrchu")
        hodnoty = [(x, foto[x], model[x]) for x in sorted(foto.keys() & model.keys())]
    else:
        if not 2 <= len(profil.get("rady", [])) <= 3:
            raise ValueError("Pro graf zadej dvě nebo tři řady.")
        if any(not isinstance(r, list) or len(r) != 2 or not all(isinstance(s, str) and s for s in r)
               for r in profil["rady"]):
            raise ValueError("Řada grafu potřebuje popisek a název sloupce.")
        nazvy, sloupce = zip(*profil["rady"], strict=True)
        if any(len(n) > 24 for n in nazvy):
            raise ValueError("Zkrať názvy řad na nejvýše 24 znaků.")
        klice = [profil["x"], *sloupce]
        with (slozka / profil["csv"]).open(encoding="utf-8-sig", newline="") as f:
            hodnoty = [[float(r[k]) for k in klice] for r in csv.DictReader(f)]
    if len(hodnoty) < 2 or not all(math.isfinite(x) for r in hodnoty for x in r):
        raise ValueError("Graf vyžaduje aspoň dva řádky s platnými hodnotami.")
    x, *y = zip(*hodnoty)
    if any(a >= b for a, b in zip(x, x[1:])):
        raise ValueError("Sloupce fotografie v CSV musí být seřazené vzestupně bez duplicit.")
    chyby = [statistics.fmean(abs(a - b) for a, b in zip(y[0], yj)) for yj in y[1:]]
    return nazvy, x, y, chyby


def jpg(d, obrazky, cesta):
    """Fotografie a model ve stejné velikosti. Popisky leží mimo porovnávané plochy."""
    dvojice = [obrazky[k].copy() for k in ("foto", "render")]
    for obraz in dvojice:
        obraz.thumbnail((1080, 960), Image.Resampling.LANCZOS)
    w, h = dvojice[0].size
    if w < 360:  # Drobné náhledy vycentruj, neroztahuj je.
        w = 360
    sirka = 2 * w + 104
    vysledek = Image.new("RGB", (sirka, h + 235), "#f4f7f4")
    pero = ImageDraw.Draw(vysledek)

    def radek(x, y, s, velikost, barva, max_sirka, styl="tucne"):
        font = ImageFont.truetype(pismo(styl), velikost)
        while pero.textlength(s, font) > max_sirka and velikost > 17:
            velikost -= 1
            font = ImageFont.truetype(pismo(styl), velikost)
        if pero.textlength(s, font) > max_sirka:
            raise ValueError("Zkrať název nebo údaj o autorství pro srovnávací obrázek.")
        pero.text((x, y), s, font=font, fill=barva, anchor="lt")

    radek(40, 30, "GEOLOKACE FOTOGRAFIÍ V ČR", 23, ZELENA, sirka - 80)
    radek(40, 68, d["nazev"], 49, INKOUST, sirka - 80)
    for i, obr in enumerate(dvojice):
        x = 40 + i * (w + 24)
        radek(x, 138, ("01   Fotografie", "02   Model povrchu")[i], 28, SEDA, w)
        vysledek.paste(obr, (x + (w - obr.width) // 2, 180))
    radek(40, 200 + h, d["autorstvi"] or "Geolokace fotografií v ČR", 22, SEDA, sirka - 80, "text")
    vysledek.save(cesta, quality=94, subsampling=0, optimize=True)


def komprese(im):
    stream = BytesIO()
    im.save(stream, "JPEG", quality=96, subsampling=0, optimize=True)
    stream.seek(0)
    return stream


def vloz_obrazek(im, png=False):
    if png:
        stream = BytesIO()
        im.save(stream, "PNG", optimize=True)
    else:
        stream = komprese(im)
    mime = "image/png" if png else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(stream.getvalue()).decode("ascii")


def html(d, obrazky, cesta):
    from string import Template
    sablona = Template((ASSETS / "srovnani.html").read_text(encoding="utf-8"))
    volba = ""
    if "prekryv" in obrazky:
        volba = '<button type="button" aria-pressed="false" id="volba">Ukázat překryv</button>'
    obsah = sablona.substitute(
        nazev=escape(d["nazev"]), zaver=escape(d["zaver"]), legenda=escape(d["legenda"]),
        autorstvi=escape(d["autorstvi"]), volba=volba, poznamka=escape(d["poznamka"]),
        foto=vloz_obrazek(obrazky["foto"]), render=vloz_obrazek(obrazky["render"], png=True),
        prekryv=vloz_obrazek(obrazky["prekryv"]) if volba else "",
        mapa=f'<a href="{escape(d["mapa"])}">Otevřít mapu</a>' if d["mapa"] else "",
        parametry="".join(f"<div><dt>{escape(k)}</dt><dd>{escape(v)}</dd></div>"
                          for k, v in d["parametry"]),
    )
    cesta.write_text(obsah, encoding="utf-8")


class Zprava:
    """Souřadnice textového kurzoru y roste směrem dolů, vzdálenosti jsou v bodech."""
    def __init__(self, cesta, nazev):
        for styl in PISMA:
            pdfmetrics.registerFont(TTFont(styl, pismo(styl)))
        self.c = Canvas(str(cesta), pagesize=A4, invariant=True, lang="cs-CZ")
        self.c.setTitle(nazev)
        self.c.setAuthor("Geolokace fotografií v ČR")
        self.strana = 0
        self.nova()

    def napis(self, x, y, s, vel=11, styl="text", barva=INKOUST, odkaz=None):
        self.c.setFillColor(barva)
        self.c.setFont(styl, vel)
        self.c.drawString(x, V - y, s)
        if odkaz:
            dx = pdfmetrics.stringWidth(s, styl, vel)
            self.c.linkURL(odkaz, (x, V-y-3, x+dx, V-y+vel))
            self.c.setStrokeColor(barva)
            self.c.setLineWidth(0.35)
            self.c.line(x, V-y-2, x+dx, V-y-2)

    def linka(self, y):
        self.c.setStrokeColor(LINKA)
        self.c.setLineWidth(.7)
        self.c.line(OKRAJ, V-y, S-OKRAJ, V-y)

    def nova(self):
        if self.strana:
            self.c.showPage()
        self.strana += 1
        self.napis(OKRAJ, 34, "GEOLOKACE FOTOGRAFIÍ V ČR", 10, "tucne", ZELENA)
        self.napis(S-OKRAJ-19, 34, f"{self.strana:02}", 12, "tucne", SEDA)
        self.linka(45)
        self.y = 56

    def misto(self, vyska):
        if self.y + vyska > V - 35:
            self.nova()

    def zalom(self, s, vel, styl):
        radky = [""]
        for slovo in s.split(" "):
            if pdfmetrics.stringWidth(slovo, styl, vel) > SIRKA:
                raise ValueError("Text obsahuje příliš dlouhé slovo pro šířku stránky.")
            pokus = (radky[-1] + " " + slovo).lstrip()
            if pdfmetrics.stringWidth(pokus, styl, vel) > SIRKA:
                radky.append(slovo)
            else:
                radky[-1] = pokus
        return radky

    def text(self, s, vel=11.5, styl="text", barva=INKOUST, po=8, odkaz=None):
        radky = self.zalom(s, vel, styl)
        krok = vel * 1.32
        if len(radky) * krok < 200:
            self.misto(len(radky)*krok)
        for radek in radky:
            self.misto(krok)
            self.napis(OKRAJ, self.y+vel, radek, vel, styl, barva, odkaz)
            self.y += krok
        self.y += po

    def dvojice(self, d, obrazky):
        if d["mapa"]:
            self.napis(S-OKRAJ-95, 34, "Otevřít mapu", 10, "tucne", ZELENA, d["mapa"])
        self.text(d["nazev"], 27, "tucne", po=5)
        self.text(d["zaver"], 13, po=10)
        if d["parametry"]:
            self.text("     /     ".join(f"{k}  {v}" for k, v in d["parametry"]), 11, "tucne", ZELENA, 14)
        w, h = obrazky["foto"].size
        sirka = (SIRKA-10)/2
        vyska = min(290, sirka*h/w)
        self.misto(24+vyska)
        for i, k in enumerate(("foto", "render")):
            x = OKRAJ+i*(sirka+10)
            self.napis(x, self.y+11, ("01   Fotografie", "02   Model povrchu")[i], 11, "tucne", SEDA)
            obraz = komprese(obrazky[k]) if i == 0 else obrazky[k]
            self.c.drawImage(ImageReader(obraz), x, V-self.y-vyska-18, sirka, vyska,
                             preserveAspectRatio=True)
        self.y += 32+vyska
        if "prekryv" in obrazky:
            vyska = min(346, SIRKA*h/w)
            # Neodtrhni legendu nebo původ snímku na jinak prázdnou stránku.
            popisky = sum(len(self.zalom(d[k], vel, "text")) * vel * 1.32 + mezera
                          for k, vel, mezera in (("legenda", 11, 12), ("poznamka", 11, 12),
                                                ("autorstvi", 10, 6)) if d[k])
            zbyva = V - 38 - self.y - 24 - popisky
            if zbyva >= min(vyska, 150):
                vyska = min(vyska, zbyva)
            self.misto(vyska+min(65, 24+popisky))
            self.napis(OKRAJ, self.y+11, "03   Projekce do fotografie", 11, "tucne", SEDA)
            self.c.drawImage(ImageReader(komprese(obrazky["prekryv"])), OKRAJ, V-self.y-vyska-18, SIRKA,
                             vyska, preserveAspectRatio=True)
            self.y += vyska+24
        if d["legenda"]:
            self.text(d["legenda"], 11, po=12)
        if d["poznamka"]:
            self.text(d["poznamka"], 11, po=12)
        if d["autorstvi"]:
            self.misto(6 + 13.2 * len(self.zalom(d["autorstvi"], 10, "text")))
            self.linka(self.y)
            self.y += 6
            self.text(d["autorstvi"], 10, barva=SEDA, po=0)

    def graf(self, nazvy, x, y, chyby):
        self.misto(224)
        self.text("Profil obzoru", 19, "tucne", po=5)
        for i, jmeno in enumerate(nazvy):
            s = jmeno
            if i:
                s += "   " + f"{chyby[i-1]:.1f} px".replace(".", ",")
            if pdfmetrics.stringWidth(s, "tucne", 11) > SIRKA/len(y)-10:
                raise ValueError("Zkrať název řady v grafu.")
            self.napis(OKRAJ + i*SIRKA/len(y), self.y+10, s, 11, "tucne", BARVY[i])
        self.y += 25
        minimum, maximum = min(map(min, y)), max(map(max, y))
        krok = max(1, math.ceil((maximum-minimum)/4))
        if krok >= 5:
            krok = math.ceil(krok/5)*5
        y0 = krok * math.floor(minimum/krok)
        while y0 + 4*krok < maximum:
            krok += 1
        y1 = y0 + 4*krok
        for i in range(5):
            yy = self.y+24*i
            self.linka(yy)
            self.napis(OKRAJ, yy+9, f"{y0+(y1-y0)*i/4:g}".replace(".", ","), 9, "text", SEDA)
            self.napis(OKRAJ+40+i*(SIRKA-55)/4-7, self.y+111, f"{x[0]+(x[-1]-x[0])*i/4:.0f}",
                       9, "text", SEDA)
        for i in reversed(range(len(y))):
            krivka = self.c.beginPath()
            for j, (xx, yy) in enumerate(zip(x, y[i])):
                bod = krivka.lineTo if j and xx-x[j-1] <= 1 else krivka.moveTo
                sx = OKRAJ+40+(xx-x[0])/(x[-1]-x[0])*(SIRKA-55)
                sy = V-self.y-(yy-y0)/(y1-y0)*96
                bod(sx, sy)
                if (not j or xx-x[j-1] > 1) and (j+1 == len(x) or x[j+1]-xx > 1):
                    self.c.setFillColor(BARVY[i])
                    self.c.circle(sx, sy, 1.3, fill=1, stroke=0)
            self.c.setStrokeColor(BARVY[i])
            self.c.setLineWidth(.85 if i == 0 else 1.25)
            self.c.drawPath(krivka)
        self.y += 119
        self.text(f"Vodorovně jsou sloupce snímku, svisle řádky od horního okraje. Čísla u modelů "
                  f"udávají průměr absolutních svislých odchylek v pixelech ({len(x)} sloupců).",
                  10, barva=SEDA, po=10)

    def dokoncit(self, d, obrazky, profil):
        self.dvojice(d, obrazky)
        if profil:
            if self.strana == 1:
                self.nova()
            self.graf(*profil)
        for titulek, text in d["rozbor"]:
            self.misto(67)
            self.text(titulek, 15, "tucne", po=4)
            self.text(text, po=11)
        if d["zdroje"]:
            self.misto(35+min(8, len(d["zdroje"]))*16)
            self.linka(self.y)
            self.y += 4
            self.text("Datové zdroje", 13, "tucne", po=3)
            for nazev, odkaz in d["zdroje"]:
                self.text(nazev, 10.5, "text", ZELENA, 2, odkaz)
        self.c.save()


def vytvor(zadani: Path, vystup: Path | None = None, graf=None):
    slozka = zadani.parent
    d = nacti_popis(zadani)
    obrazky = nacti_obrazky(d, slozka)
    if graf:
        d["profil"] = {"foto": graf[0].resolve(), "model": graf[1].resolve()}
    profil = nacti_profil(d["profil"], slozka) if d.get("profil") else None
    cil = vystup or slozka
    cil.mkdir(parents=True, exist_ok=True)
    soubory = [cil / jmeno for jmeno in ("srovnani.jpg", "srovnani.html", "zprava.pdf")]
    for k in ("foto", "render", "prekryv"):
        if d[k] and (slozka / d[k]).resolve() in [s.resolve() for s in soubory]:
            raise ValueError("Vstup se shoduje s výstupem. Zvol jiný adresář přes --vystup.")
    jpg(d, obrazky, soubory[0])
    html(d, obrazky, soubory[1])
    zprava = Zprava(soubory[2], d["nazev"])
    zprava.dokoncit(d, obrazky, profil)
    return soubory


if __name__ == "__main__":
    parser = Prikaz(description=__doc__, add_help=False)
    parser.add_argument("-h", "--help", action="help", help="Zobrazit nápovědu")
    vstup = parser.add_mutually_exclusive_group(required=True)
    vstup.add_argument("zadani", type=Path, nargs="?", help="JSON s popisem a cestami k obrázkům")
    vstup.add_argument("--sablona", type=Path, metavar="SOUBOR", help="Vytvořit nový formulář JSON")
    parser.add_argument("--vystup", type=Path, help="Cílový adresář, výchozí je složka se zadáním")
    parser.add_argument("--graf", type=Path, nargs=2, metavar=("FOTO_CSV", "MODEL_CSV"),
                        help="Přidat do PDF porovnání měřeného a modelového obzoru podle sloupců x,y")
    args = parser.parse_args()
    try:
        if args.sablona:
            if args.vystup or args.graf:
                parser.error("Při tvorbě šablony zadej jen --sablona a cestu k souboru.")
            zapis_sablonu(args.sablona)
            print(f"Šablona je v souboru {args.sablona}")
        else:
            for cesta in vytvor(args.zadani, args.vystup, args.graf):
                print(cesta)
    except FileExistsError as chyba:
        parser.error(f"Soubor už existuje. Zvol jiný název ({chyba.filename}).")
    except (OSError, KeyError, TypeError, ValueError, csv.Error) as chyba:
        parser.error(str(chyba))
