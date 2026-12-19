"""Promítni orientační body do fotky. Volitelně dolaď kameru podle vybraných bodů."""

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy.optimize import least_squares

if __package__:
    from .teren import Model, R, pozice
else:
    from teren import Model, R, pozice


def promitni(poloha, body, w, h):
    """Směr od severu sítě, kladný sklon vzhůru, kladný náklon po směru hodin."""
    x, y, z, az, fov, sklon, naklon = poloha
    a, p, l = np.radians([az, sklon, naklon])
    f = w / (2 * np.tan(np.radians(fov / 2)))
    dx, dy, dz = (body - [x, y, z]).T
    dolu = -dz + (dx * dx + dy * dy) / (2 * R)
    bok = dx * np.cos(a) - dy * np.sin(a)
    dal = dx * np.sin(a) + dy * np.cos(a)
    hloubka = dal * np.cos(p) - dolu * np.sin(p)
    v = dal * np.sin(p) + dolu * np.cos(p)
    slozky = np.c_[bok * np.cos(l) - v * np.sin(l), v * np.cos(l) + bok * np.sin(l)]
    pixely = [w / 2 - 0.5, h / 2 - 0.5] + f * slozky / np.maximum(hloubka[:, None], 0.01)
    return pixely, hloubka


def spust(model, foto, kamera, body, vystup, dolad=False):
    m = Model(model)
    with Image.open(foto) as im:
        obraz = ImageOps.exif_transpose(im).convert("RGB")
    c = json.loads(kamera.read_text(encoding="utf-8"))
    with body.open(encoding="utf-8-sig", newline="") as f:
        zaznamy = list(csv.DictReader(f))
    if not zaznamy:
        raise ValueError("Chybí orientační body.")
    xyz = np.array([[float(r[k]) for k in ("x", "y", "z")] for r in zaznamy])
    cil = np.array([[float(r.get(k, "") or "nan") for k in ("u", "v")] for r in zaznamy])
    kal = np.array([r.get("role") == "ladit" for r in zaznamy])
    if not np.isfinite(xyz).all() or not np.isfinite(cil[kal]).all():
        raise ValueError("Každý bod potřebuje xyz a každý bod pro ladění také uv.")
    t = np.array(
        [c["x"], c["y"], c["azimut"], c["fov"], c.get("sklon", 0), c.get("naklon", 0)], dtype=float
    )
    oko = c.get("oko", 1.6)

    def pohled(q):
        x, y, az, fov, sklon, naklon = q
        poloha = [x, y, m.oko(x, y, oko), az, fov, sklon, naklon]
        return promitni(poloha, xyz, *obraz.size)

    if dolad:
        if sum(kal) < 4:
            raise ValueError("Pro ladění označ nejméně čtyři prostorově rozložené body.")
        if (pohled(t)[1][kal] <= 0).any():
            raise ValueError("Některý bod pro ladění leží za kamerou.")
        meze = np.array([60.0, 60.0, 12.0, 16.0, 10.0, 6.0])

        def rezidua(d):
            try:
                uv, _ = pohled(t + d)
                return np.r_[(uv[kal] - cil[kal]).ravel(), 3 * d / meze]
            except ValueError:
                return np.full(2 * sum(kal) + 6, 1.0e5)

        mini = np.maximum(-meze, [-np.inf, -np.inf, -np.inf, 5.1 - t[3], -56 - t[4], -32 - t[5]])
        maxi = np.minimum(meze, [np.inf, np.inf, np.inf, 154 - t[3], 56 - t[4], 32 - t[5]])
        res = least_squares(
            rezidua,
            np.zeros(6),
            bounds=(mini, maxi),
            x_scale=meze,
            loss="soft_l1",
            f_scale=2,
            max_nfev=150,
        )
        if not res.success:
            raise ValueError("Ladění nekonvergovalo. Zkontroluj výchozí polohu a přiřazení bodů.")
        t += res.x
    uv, hl = pohled(t)
    kresli = ImageDraw.Draw(obraz)
    vystup.mkdir(exist_ok=True, parents=True)
    s = max(4, round(obraz.width / 175))
    chyby = []
    with (vystup / "body.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cislo", "role", "model_u", "model_v", "odchylka_px", "v_zaberu"])
        for i, ((u, v), (a, b), vzd) in enumerate(zip(uv, cil, hl)):
            vystih = 0 <= u < obraz.width and 0 <= v < obraz.height and vzd > 0
            chyba = ""
            if np.isfinite(a + b) and vzd > 0:
                chyba = round(float(np.hypot(u - a, v - b)), 2)
                if not kal[i]:
                    chyby.append(chyba)
                if vystih:
                    kresli.line([(u, v), (a, b)], fill="#141e27", width=3)
                kresli.ellipse((a - s, b - s, a + s, b + s), outline="#ff9b35", width=3)
            if vystih:
                kresli.line([(u - s, v), (u + s, v)], fill="#36eee2", width=3)
                kresli.line([(u, v - s), (u, v + s)], fill="#36eee2", width=3)
                kresli.text(
                    (u + s, v + s), str(i + 1), fill="white", stroke_width=2, stroke_fill="black"
                )
            w.writerow(
                [
                    i + 1,
                    "ladit" if kal[i] else "kontrola",
                    round(u, 2) if vzd > 0 else "",
                    round(v, 2) if vzd > 0 else "",
                    chyba,
                    int(vystih),
                ]
            )
    obraz.save(vystup / "body.png")
    c.update(zip(("x", "y", "azimut", "fov", "sklon", "naklon"), t.tolist()))
    (vystup / "kamera.json").write_text(json.dumps(c, indent=2), encoding="utf-8")
    print(pozice(*t[:3])["mapa"])
    if chyby:
        print(
            f"Kontrolních bodů před kamerou {len(chyby)}, medián vzdálenosti {np.median(chyby):.2f} px."
        )
    else:
        print("Chybí nezávislé kontrolní měření před kamerou.")


if __name__ == "__main__":
    p = Prikaz(description=__doc__)
    p.add_argument("model", type=Path, help="Výškopis NPZ")
    p.add_argument("foto", type=Path)
    p.add_argument("kamera", type=Path, help="Počáteční kamera JSON")
    p.add_argument("body", type=Path, help="CSV x,y,z (EPSG 5514, Bpv), u,v (pixely) a role")
    p.add_argument("--dolad", action="store_true", help="Použije jen body s rolí ladit.")
    p.add_argument("-o", "--vystup", type=Path, required=True, help="Složka výsledků")
    try:
        spust(**vars(p.parse_args()))
    except (ValueError, KeyError, OSError) as exc:
        p.error(f"Nelze promítnout body. {exc}")
