"""Perspektivní pohled z výškopisu ČÚZK. Veškeré úhly na vstupu jsou ve stupních."""

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from pyproj import Geod, Transformer
from scipy.ndimage import gaussian_filter, map_coordinates

# Efektivní poloměr Země s přibližnou atmosférickou refrakcí.
R = 7_400_000.0


class Model:
    def __init__(self, soubor):
        with np.load(soubor, allow_pickle=False) as m:
            self.x0, self.y0, self.k = [float(m[p].item()) for p in ("x0", "y0", "krok")]
            self.z = m["z"].astype("f4")
            self.p = m["povrch"].astype("f4") if "povrch" in m else self.z
        if self.k <= 0 or self.z.ndim != 2 or self.z.shape != self.p.shape or min(self.z.shape) < 2:
            raise ValueError("Chybná velikost mřížky, krok nebo rozměry DMP.")
        for a in [self.z, self.p]:
            a[(a < -500) | (a > 9000)] = np.nan

    def cti(self, a, x, y):
        i, j = np.broadcast_arrays((self.y0 - y) / self.k - 0.5, (x - self.x0) / self.k - 0.5)
        return map_coordinates(a, [i.ravel(), j.ravel()], order=1, cval=np.nan).reshape(i.shape)

    def oko(self, x, y, vyska):
        z = float(self.cti(self.z, x, y))
        if not np.isfinite(z) or vyska <= 0:
            raise ValueError("Kamera musí být nad platnou částí terénu.")
        return z + vyska


def pozice(x, y, azimut):
    """Pro skutečný azimut převeď dva blízké body do WGS 84."""
    tr = Transformer.from_crs(5514, 4326, always_xy=True)
    a = np.radians(azimut)
    p = tr.transform(x, y)
    q = tr.transform(x + 100 * np.sin(a), y + 100 * np.cos(a))
    smer = Geod(ellps="WGS84").inv(*p, *q)[0] % 360
    return dict(
        sirka=p[1],
        delka=p[0],
        zemepisny_azimut=smer,
        mapa=f"https://mapy.cz/letecka?source=coor&id={p[0]:.6f}%2C{p[1]:.6f}&x={p[0]:.6f}&y={p[1]:.6f}&z=17",
    )


def projekce(m, c, w, h):
    """Prolož paprsky sloupci snímku. Ukládej jen části profilu viditelné z kamery."""
    x, y, a = c["x"], c["y"], np.radians(c["azimut"])
    oko = m.oko(x, y, c.get("oko", 1.6))
    p, l = np.radians([c.get("sklon", 0), c.get("naklon", 0)])
    dosah = c.get("dosah", 2000)
    od, do = c.get("blizky", [dosah / 10, dosah / 3])
    if not (5 < c["fov"] < 155 and 0 <= od < do <= dosah and abs(p) < 1 and abs(l) < 0.6):
        raise ValueError("Zkontroluj zorný úhel, orientaci kamery a vzdálenosti.")
    f = w / (2 * np.tan(np.radians(c["fov"]) / 2))
    sp, cp, sl, cl = np.sin(p), np.cos(p), np.sin(l), np.cos(l)
    sa, ca = np.sin(a), np.cos(a)
    # Vzdálenost podél vodorovné osy pohledu, vepředu jemnější krok.
    d = np.unique(
        np.r_[
            np.geomspace(0.6, min(160, dosah), 560),
            np.arange(min(160, dosah), dosah, max(0.6, m.k * 0.48, dosah / 5500)),
            dosah,
        ]
    )
    d = d[:, None]
    obzor, hreben = np.full((2, w), np.nan)
    hloubka, zem, vyska, stin = np.full((4, h, w), np.nan, dtype="f4")
    # Stínování je pouze ilustrativní. Nesmí se použít k odhadu času pořízení.
    gy, gx = np.gradient(gaussian_filter(m.z, 0.9), m.k)
    relief = np.clip(1 + 0.85 * gx + 0.65 * gy, 0.60, 1.34)
    for start in range(0, w, 96):
        sloupce = np.arange(start, min(w, start + 96))
        u = (sloupce + 0.5 - w / 2) / f
        bocni = d * u
        # Řešení rovnice x_snímek = konst. při náklonu a nenulovém sklonu.
        for _ in range(3):
            xx = x + d * sa + bocni * ca
            yy = y + d * ca - bocni * sa
            z, pov = m.cti(m.z, xx, yy), m.cti(m.p, xx, yy)
            navic = np.where((pov - z >= 1.6) & (pov - z < 80), pov - z, 0)
            dolu = oko - z + (d * d + bocni * bocni) / (2 * R)
            k = dolu - navic
            bok = (u * (d * cp - k * sp) + sl * (d * sp + k * cp)) / cl
            if _ < 2:
                bocni = np.where(np.isfinite(bok), bok, bocni)
        vzd = np.hypot(d, bocni)

        def radek(v, bocni=bocni):
            hl = d * cp - v * sp
            return np.where(hl > 0, h / 2 + f * (cl * (d * sp + v * cp) + sl * bocni) / hl, np.nan)

        ry, rz = radek(k), radek(dolu)
        blizko = (vzd >= od) & (vzd <= do) & np.isfinite(rz)
        hb = np.min(np.where(blizko, rz, np.inf), axis=0)
        hreben[sloupce] = np.where(np.isfinite(hb), hb, np.nan)
        svetlo = m.cti(relief, xx, yy)
        for j, i in enumerate(sloupce):
            prof = np.where(np.isfinite(ry[:, j]), ry[:, j], np.inf)
            vid = np.minimum.accumulate(prof)
            if not np.isfinite(vid[-1]):
                continue
            obzor[i] = vid[-1]
            # Nejbližší průsečík, bez prokreslení přes vzdálené překryté svahy.
            radky = np.arange(max(0, int(np.ceil(vid[-1] - 0.5))), h)
            index = np.searchsorted(-vid, -radky - 0.5)
            if not len(index):
                continue
            for cil, hodnota in zip((hloubka, zem, vyska, stin), (vzd, z, navic, svetlo)):
                cil[radky, i] = hodnota[index, j]
    if not np.isfinite(obzor).any():
        raise ValueError("Model nedosahuje ve směru pohledu k žádnému platnému bodu.")
    # Roh má souřadnici 0, ale zapsané křivky číslují středy pixelů od 0.
    return obzor - 0.5, hreben - 0.5, hloubka, zem, vyska, stin


def vykresli(foto, data, interval):
    obzor, hreben, hloubka, zem, vyska, stin = data
    h, w = zem.shape
    jas = np.nan_to_num(stin, nan=1.0) * (1 - np.minimum(np.nan_to_num(vyska), 35.0) * 0.009)
    rgb = np.where((vyska >= 1.6)[..., None], [42, 91, 77], [168, 186, 114]) * jas[..., None]
    opar = (1 - np.exp(-np.nan_to_num(hloubka) / 4100))[..., None]
    rgb = rgb * (1 - opar) + np.array([185, 204, 218]) * opar
    nebe = np.linspace([172, 202, 220], [243, 244, 224], h)[:, None, :]
    rgb = np.where(np.isfinite(zem)[..., None], rgb, nebe)
    obraz = Image.fromarray(np.uint8(np.clip(rgb, 0, 255)))
    maska = np.zeros((h, w), dtype=bool)
    if interval > 0:
        for osa in (0, 1):
            # Čáry přes velké hloubkové skoky by vytvořily falešné spojnice.
            v = np.floor(zem / interval)
            u = (np.diff(v, axis=osa) != 0) & (np.abs(np.diff(hloubka, axis=osa)) < 12)
            u &= np.diff((vyska >= 1.6).astype(int), axis=osa) == 0
            if osa == 0:
                maska[1:, :] |= u
            if osa == 1:
                maska[:, 1:] |= u
    maska &= vyska < 1.6
    linky = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    linky.putalpha(Image.fromarray(np.uint8(maska) * 190))
    mer = 3
    vektor = Image.new("RGBA", (w * mer, h * mer))
    kresli = ImageDraw.Draw(vektor)
    for profil, barva in [(hreben, "#ff9b35"), (obzor, "#36eee2")]:
        for i in range(1, w):
            y1, y2 = profil[i - 1 : i + 1]
            if np.isfinite(y1 + y2) and abs(y2 - y1) < max(h * 0.06, 10):
                body = [((i - 1) * mer, y1 * mer), (i * mer, y2 * mer)]
                kresli.line(body, fill="#15242c", width=4 * mer)
                kresli.line(body, fill=barva, width=2 * mer)
    linky.alpha_composite(vektor.resize((w, h), Image.Resampling.LANCZOS))
    prekryv = Image.alpha_composite(foto.convert("RGBA"), linky).convert("RGB")
    return obraz, linky, prekryv


def spust(model, foto, kamera, vystup):
    cesta = Path(vystup)
    cesta.mkdir(exist_ok=True, parents=True)
    c = json.loads(Path(kamera).read_text(encoding="utf-8"))
    with Image.open(foto) as im:
        snimek = ImageOps.exif_transpose(im).convert("RGB")
    data = projekce(Model(model), c, *snimek.size)
    for nazev, obraz in zip(
        ["render", "linky", "prekryv"], vykresli(snimek, data, c.get("vrstevnice", 5))
    ):
        obraz.save(cesta / (nazev + ".png"))
    with (cesta / "profil.csv").open("w", newline="", encoding="utf-8") as f:
        zapis = csv.writer(f)
        zapis.writerow(["x", "y", "blizky_y"])
        for i, dvojice in enumerate(zip(*data[:2])):
            zapis.writerow([i] + [round(v, 2) if np.isfinite(v) else "" for v in dvojice])
    poloha = pozice(c["x"], c["y"], c["azimut"])
    (cesta / "poloha.json").write_text(json.dumps(poloha, indent=2), encoding="utf-8")
    print(
        f"Výhled v {cesta} · zeměpisný azimut {poloha['zemepisny_azimut']:.1f}° · {poloha['mapa']}"
    )


if __name__ == "__main__":
    p = Prikaz(description=__doc__)
    p.add_argument("model", help="Výškopis NPZ v EPSG 5514")
    p.add_argument("foto", help="Fotografie bez černých pruhů")
    p.add_argument("kamera", help="Soubor JSON s orientací a polohou")
    p.add_argument("-o", "--vystup", required=True, help="Adresář pro PNG, profil a polohu")
    try:
        spust(**vars(p.parse_args()))
    except (ValueError, KeyError, OSError) as exc:
        p.error(f"Nelze sestavit výhled. {exc}")
