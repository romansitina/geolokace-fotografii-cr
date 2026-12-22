"""Animace obrazové stopy, mapy, promítnutého obzoru a komentářů."""

import itertools
import json
import math
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

import numpy as np
import skia as sk
from PIL import Image, ImageOps

PISMA = Path(__file__).resolve().parents[1] / "assets" / "pisma"
RGBA = sk.ColorType.kRGBA_8888_ColorType


def nabeh(x):
    x = max(0.0, min(x, 1.0))
    return x * x * (3 - 2 * x)


def barva(rgb, alfa=1):
    return int(rgb.lstrip("#"), 16) | (round(255 * min(1, max(alfa, 0))) << 24)


def pero(c, a=1, sirka=0):
    p = sk.Paint(AntiAlias=True, Color=barva(c, a))
    if sirka:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(sirka)
        p.setStrokeCap(sk.Paint.kRound_Cap)
        p.setStrokeJoin(sk.Paint.kRound_Join)
    return p


@lru_cache(maxsize=2)
def rez(tucne):
    return sk.Typeface.MakeFromFile(
        str(PISMA / ("SourceSans3-" + ("Semibold" if tucne else "Regular") + ".ttf"))
    )


@lru_cache(maxsize=128)
def pismo(velikost, tucne=False):
    f = sk.Font(rez(tucne), velikost)
    f.setSubpixel(True)
    f.setHinting(sk.FontHinting.kNone)
    return f


@lru_cache(maxsize=4)
def obrazek(cesta):
    with Image.open(cesta) as im:
        rgb = ImageOps.exif_transpose(im).convert("RGBA")
        return sk.Image.fromarray(np.asarray(rgb), colorType=RGBA)


def casy(sazby):
    """První tik každého úseku leží na jeho začátku. Konec se již nepočítá."""
    for zac, konec, hz in sazby:
        if not (0 <= zac < konec and 0 < hz <= 120):
            raise ValueError(f"Chybná rychlost porovnání {zac, konec, hz}")
        for i in range(math.ceil((konec - zac) * hz - 1e-8)):
            yield zac + i / hz


def nacti_profily(cesta):
    data = json.loads(cesta.read_text(encoding="utf-8"))
    x = np.asarray(data["x"], float)
    krivky = [data["observed"]] + [p["y"] for p in data["profiles"]]
    y = np.asarray(krivky, float)
    if (
        len(y) < 2
        or y.ndim != 2
        or y.shape[1] != len(x)
        or not np.array_equal(x, np.arange(data["width"]))
    ):
        raise ValueError("Chybí profil nebo nesouhlasí jeho délka.")
    for p, model in zip(data["profiles"], y[1:]):
        maska = np.isfinite(y[0]) & np.isfinite(model)
        if not maska.any():
            raise ValueError("Profil a měření nemají společné sloupce.")
        mae = float(np.mean(np.abs(y[0, maska] - model[maska])))
        if not math.isclose(p["mae"], mae, abs_tol=0.00001):
            raise ValueError(
                f"{p['label']} má jinou odchylku, než vychází z dat ({mae:.3f} px)."
            )
        if "count" in p and p["count"] != maska.sum():
            raise ValueError("Nesouhlasí počet porovnaných bodů.")
    # Jediná svislá stupnice pro všechny varianty. Mezi neplatnými body nekreslit.
    lo, hi = np.nanmin(y), np.nanmax(y)
    rozpeti = max(hi - lo, data["height"] * 0.035)
    xy = []
    for radek in y:
        ok = np.flatnonzero(np.isfinite(radek))
        useky = np.split(ok, np.where(np.diff(ok) > 1)[0] + 1)
        xy.append(
            [
                np.column_stack(
                    (
                        x[j] / max(1, data["width"] - 1),
                        0.5 + (radek[j] - (lo + hi) / 2) / rozpeti,
                    )
                )
                for j in useky
                if len(j) > 1
            ]
        )
    return data["profiles"], xy


class Obraz:
    def __init__(self, plan, slozka):
        self.plan, self.slozka = plan, slozka
        self.w, self.h = plan.get("size", [1920, 1080])
        self.m = min(self.w, self.h) / 1080
        self.W, self.H = self.w / self.m, self.h / self.m
        self.pozadi, self.bila, self.akcent, self.druha = plan.get(
            "palette", ["071217", "F5F6F1", "FF8051", "8CE2EF"]
        )
        self.sceny = plan["scenes"]
        self.zac = [s["start"] for s in self.sceny] + [plan["duration"]]
        self.profily = {}
        if (
            self.zac[0] != 0
            or not self.sceny
            or not all(a < b for a, b in zip(self.zac, self.zac[1:]))
        ):
            raise ValueError(
                "První scéna musí začít v 0 s, další a konec musí mít rostoucí časy."
            )
        fps = plan.get("fps", 30)
        for i, sc in enumerate(self.sceny):
            trvani = self.zac[i + 1] - self.zac[i]
            if not any(sc.get(k) for k in ("profiles", "image", "frames")):
                raise ValueError(f"Ve scéně {i + 1} chybí image, frames nebo profiles.")
            if "frames" in sc and "image" in sc:
                raise ValueError(
                    "Zvol buď jediný obrázek image, nebo posloupnost frames."
                )
            if sc.get("fit", "contain") not in ("contain", "cover"):
                raise ValueError("fit musí být contain nebo cover.")
            if "camera" in sc and "rectify" in sc:
                raise ValueError(
                    "Rozděl korekci perspektivy a pohyb kamery do dvou scén."
                )
            for nazev in ("wipe", "rectify"):
                if (
                    nazev in sc
                    and not 0 <= sc[nazev]["from"] < sc[nazev]["to"] <= trvani + 1e-8
                ):
                    raise ValueError(f"Časy {nazev} musí ležet uvnitř scény {i + 1}.")
            if sc.get("ticks") and not sc.get("rates"):
                raise ValueError("Pro tikání ve scéně doplň rates.")
            if any(k > trvani + 1e-8 for _, k, _ in sc.get("rates", [])):
                raise ValueError("Časy rates přesahují scénu.")
            if any(
                len(r["points"]) < 2 or r.get("duration", 1) <= 0
                for r in sc.get("paths", [])
            ):
                raise ValueError("Čára potřebuje aspoň dva body a kladné trvání.")
            if "profiles" in sc:
                profily, xy = nacti_profily(self.slozka / sc["profiles"])
                t = (
                    list(casy(sc["rates"]))
                    if "rates" in sc
                    else [j * trvani / len(profily) for j in range(len(profily))]
                )
                if (
                    len(t) != len(profily)
                    or t[0] != 0
                    or t[-1] >= trvani
                    or any(a >= b for a, b in itertools.pairwise(t))
                ):
                    raise ValueError(
                        f"Scéna {i + 1} má {len(profily)} profilů. Potřebuje stejně mnoho okamžiků od nuly, dostala {len(t)}."
                    )
                frames = [math.ceil((self.zac[i] + x) * fps - 1e-7) for x in t]
                if len(set(frames)) < len(t) or frames[-1] >= min(
                    round(plan["duration"] * fps),
                    math.ceil(self.zac[i + 1] * fps - 1e-7),
                ):
                    raise ValueError(
                        "Pro všechny profily je nutný delší čas nebo vyšší fps."
                    )
                self.profily[i] = (t, profily, xy)
        self.pix = np.empty((self.h, self.w, 4), np.uint8)
        info = sk.ImageInfo.Make(self.w, self.h, RGBA, sk.AlphaType.kPremul_AlphaType)
        self.plocha = sk.Surface.MakeRasterDirect(info, self.pix)
        self.cv = self.plocha.getCanvas()
        self.cv.scale(self.m, self.m)

    def napis(self, text, x, y, vel, bar=None, tucne=False, stred=False, limit=None):
        f = pismo(vel, tucne)
        sirka = f.measureText(text)
        if limit and sirka > limit:
            vel = int(vel * limit / sirka)
            if vel < 24:
                raise ValueError(f"Zkrať text „{text}“ nebo jej rozděl na dva řádky.")
            f = pismo(vel, tucne)
        self.cv.drawString(
            text,
            x - f.measureText(text) * (0.5 if stred else 0),
            y,
            f,
            pero(bar or self.bila),
        )

    def prechod(self, shora, vyska, sila):
        y = 0 if shora else self.H
        p = sk.Paint()
        p.setShader(
            sk.GradientShader.MakeLinear(
                [(0, y), (0, y + vyska * (1 if shora else -1))],
                [
                    barva(self.pozadi, sila),
                    barva(self.pozadi, sila * 0.78),
                    barva(self.pozadi, 0),
                ],
                [0, 0.49, 1],
            )
        )
        self.cv.drawPaint(p)

    def transformace(self, im, sc, t):
        w, h = im.width(), im.height()
        z = (min if sc.get("fit", "contain") == "contain" else max)(
            self.W / w, self.H / h
        )
        if "rectify" in sc:
            r = sc["rectify"]
            body = np.asarray(r["corners"], float)
            a = nabeh((t - r["from"]) / (r["to"] - r["from"]))
            cil = np.array([[0, 0], [self.W, 0], [self.W, self.H], [0, self.H]])
            zac = (body - [w / 2, h / 2]) * z + [self.W / 2, self.H / 2]
            mat = sk.Matrix()
            if not mat.setPolyToPoly(
                list(map(tuple, body.tolist())),
                list(map(tuple, ((1 - a) * zac + a * cil).tolist())),
            ):
                raise ValueError("Z rohů nelze sestavit perspektivu.")
            return mat
        kroky = sc.get("camera", [[0, 1, w / 2, h / 2]])
        j = max(0, bisect_right([k[0] for k in kroky], t) - 1)
        k = kroky[j]
        zoom, x, y = k[1:]
        if j + 1 < len(kroky):
            konec = kroky[j + 1]
            u = nabeh((t - k[0]) / (konec[0] - k[0]))
            zoom, x, y = [(1 - u) * a + u * b for a, b in zip(k[1:], konec[1:])]
        z *= zoom
        return sk.Matrix.MakeAll(
            z, 0, self.W / 2 - x * z, 0, z, self.H / 2 - y * z, 0, 0, 1
        )

    def linka(self, body, bar, sirka, a=1):
        p = sk.Path()
        p.addPoly(body, False)
        self.cv.drawPath(p, pero(bar, a, sirka))

    def podklad(self, sc, t):
        cv = self.cv

        def vykresli(cesta):
            im = obrazek(self.slozka / cesta)
            mat = self.transformace(im, sc, t)
            cv.save()
            cv.concat(mat)
            cv.drawImage(im, 0, 0, sk.SamplingOptions(sk.CubicResampler.Mitchell()))
            cv.restore()
            return mat

        if "frames" in sc:
            j = min(len(sc["frames"]) - 1, int(t * self.plan.get("fps", 30) + 1e-7))
            mat = vykresli(sc["frames"][j])
        else:
            mat = vykresli(sc["image"])

        def pozice(bod):
            p = mat.mapXY(*bod)
            return p.x(), p.y()

        if "wipe" in sc:
            w = sc["wipe"]
            a = nabeh((t - w["from"]) / (w["to"] - w["from"]))
            x = self.W * a
            if a > 0:
                cv.save()
                cv.clipRect(sk.Rect.MakeWH(x, self.H))
                vykresli(w["image"])
                cv.restore()
                if a < 1:
                    cv.drawLine(x, 0, x, self.H, pero(self.druha, 0.9, 2))
        if sc.get("dim"):
            cv.drawPaint(pero(self.pozadi, sc["dim"]))
        for r in sc.get("paths", []):
            a = nabeh((t - r.get("at", 0)) / r.get("duration", 1.3))
            if a <= 0 or t >= r.get("until", math.inf):
                continue
            body = [pozice(p) for p in r["points"]]
            k = a * (len(body) - 1)
            if a < 1:
                b = int(k)
                body = body[: b + 1] + [
                    tuple(x + (y - x) * (k - b) for x, y in zip(body[b], body[b + 1]))
                ]
            self.linka(body, self.pozadi, 7, 0.67)
            self.linka(body, r.get("color", self.akcent), 3.7)
            if a < 1:
                cv.drawCircle(*body[-1], 6, pero(self.bila))
        for r in sc.get("marks", []):
            dt = t - r.get("at", 0)
            a = nabeh(dt / 0.36) * nabeh((r.get("until", math.inf) - t) / 0.23)
            if a <= 0:
                continue
            cv.saveLayerAlpha(None, round(a * 255))
            x, y = pozice(r["point"])
            bar = r.get("color", self.akcent)
            cv.drawCircle(x, y, 9, pero(self.pozadi, 0.92))
            cv.drawCircle(x, y, 6, pero(bar))
            cv.drawCircle(
                x,
                y,
                13 + 25 * nabeh(dt / 0.81),
                pero(bar, 0.96 - 0.89 * nabeh(dt / 0.81), 2),
            )
            if r.get("label"):
                sirka = pismo(34, True).measureText(r["label"]) + 40
                if sirka > self.W * 0.79:
                    raise ValueError("Příliš dlouhý popisek bodu.")
                dx, dy = r.get("offset", [145 if x < self.W / 2 else -145, -106])
                stred = min(
                    max(x + dx + math.copysign(sirka / 2, dx), sirka / 2 + 40),
                    self.W - 40 - sirka / 2,
                )
                v = min(max(70, y + dy), self.H - 70)
                body = [
                    (x, y),
                    (stred - math.copysign(sirka / 2 + 24, dx), v),
                    (stred, v),
                ]
                self.linka(body, self.pozadi, 5, 0.75)
                self.linka(body, bar, 2.1)
                cv.drawRect(
                    sk.Rect.MakeXYWH(stred - sirka / 2, v - 31, sirka, 62),
                    pero(self.pozadi, 0.95),
                )
                self.napis(r["label"], stred, v + 11, 34, tucne=True, stred=True)
            cv.restore()

    def graf(self, i, t):
        """Pouze příslušný změřený profil. Mezi variantami neinterpolovat."""
        cas, profily, xy = self.profily[i]
        j = max(0, bisect_right(cas, t + 1e-8) - 1)
        p = profily[j]
        cv = self.cv
        x, y = self.W * 0.075, self.H * 0.362
        w, h = self.W - 2 * x, self.H * 0.33
        for k in range(13):
            cv.drawLine(
                x + k * w / 12,
                y - 20,
                x + k * w / 12,
                y + h + 20,
                pero(self.bila, 0.125, 1.3),
            )
        for k in range(5):
            cv.drawLine(
                x, y + h * k / 4, x + w, y + h * k / 4, pero(self.bila, 0.15, 1.4)
            )
        for u, bar in [(xy[0], self.akcent), (xy[j + 1], self.druha)]:
            for cast in u:
                body = ((cast * [w, h]) + [x, y]).tolist()
                self.linka(list(map(tuple, body)), bar, 3.8, 0.96)
        self.napis(p["label"], x, y - 80, 53, tucne=True, limit=w * 0.45)
        cislo = f"{p['mae']:.2f}".replace(".", ",")
        self.napis(
            cislo + " px",
            self.W - x - w * 0.175,
            y - 80,
            68,
            self.druha,
            True,
            True,
            w * 0.32,
        )
        foto, model = self.sceny[i].get("legend", ["Fotografie", "Výpočet"])
        self.napis(foto, x, y + h + 86, 35, self.akcent, True, limit=0.28 * w)
        self.napis(
            model, x + w * 0.31, y + h + 86, 35, self.druha, True, limit=0.28 * w
        )
        self.napis(
            f"{j + 1}  /  {len(profily)}",
            x + w * 0.85,
            y + h + 86,
            36,
            stred=True,
            limit=0.26 * w,
        )

    def scena(self, i, t):
        cv, sc = self.cv, self.sceny[i]
        cv.drawPaint(pero(self.pozadi))
        obraz = "image" in sc or "frames" in sc
        if obraz:
            self.podklad(sc, t)
        if i in self.profily:
            if obraz:
                cv.drawPaint(pero(self.pozadi, 0.82))
            self.graf(i, t)
        for zac, konec, text in sc.get("comments", []):
            if zac <= t < konec:
                sc = {**sc, "caption": text}
                break
        u = nabeh((t - sc.get("text_at", 0)) / 0.45)
        if u > 0 and any(sc.get(k) for k in ("title", "kicker", "caption", "credit")):
            cv.saveLayerAlpha(None, round(255 * u))
            okraj = self.W * 0.062
            if sc.get("title") or sc.get("kicker"):
                if i not in self.profily:
                    self.prechod(True, 370, 0.95)
                stred = sc.get("center", False)
                x = self.W / 2 if stred else okraj
                if sc.get("kicker"):
                    self.napis(
                        sc["kicker"].upper(),
                        x,
                        93,
                        30,
                        self.akcent,
                        True,
                        stred,
                        self.W * 0.86,
                    )
                radky = sc.get("title", "").splitlines()
                for j, r in enumerate(radky):
                    self.napis(
                        r,
                        x,
                        (180 if sc.get("kicker") else 125) + j * 79 + (1 - u) * 11,
                        76,
                        stred=stred,
                        limit=self.W * 0.87,
                    )
            if sc.get("caption") or sc.get("credit"):
                self.prechod(False, 273, 0.96)
                radky = sc.get("caption", "").splitlines()
                y = self.H - (107 if sc.get("credit") else 78)
                for j, r in enumerate(reversed(radky)):
                    self.napis(
                        r, okraj, y - j * 51, 43, tucne=True, limit=self.W * 0.875
                    )
                if sc.get("credit"):
                    self.napis(
                        sc["credit"], okraj, self.H - 38, 25, limit=self.W * 0.88
                    )
            cv.restore()

    def snimek(self, t):
        """Pohled do sdíleného bufferu RGBA, platný do dalšího volání."""
        i = min(len(self.sceny) - 1, max(0, bisect_right(self.zac, t) - 1))
        dt = t - self.zac[i]
        delka = min(
            self.sceny[i].get("fade", 0 if i in self.profily else 0.32),
            0.4 * (self.zac[i + 1] - self.zac[i]),
        )
        if i and dt < delka:
            self.scena(i - 1, self.zac[i] - self.zac[i - 1])
            self.cv.saveLayerAlpha(None, round(nabeh(dt / delka) * 255))
            self.scena(i, dt)
            self.cv.restore()
        else:
            self.scena(i, dt)
        return self.pix
