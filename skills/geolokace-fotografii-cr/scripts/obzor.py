"""Měření obzoru, porovnání profilů a hledání kamery na seznamu stanovišť."""

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy.optimize import least_squares

if __package__:
    from .teren import Model, R, pozice
else:
    from teren import Model, R, pozice


def nacti(soubor):
    with open(soubor, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def profil(soubor):
    body = [(float(r["x"]), float(r["y"])) for r in nacti(soubor) if r.get("y") and r.get("x")]
    if not body or not np.isfinite(body).all() or len({b[0] for b in body}) < len(body):
        raise ValueError("CSV musí mít jedinečné číselné x a platné y. Vynechaná y nech prázdná.")
    return np.array(sorted(body)).T


def zmer(foto, vystup, pas, prah, sloupce=None):
    """První tmavý pixel v zadaném pásu. Pravý a dolní konec se nezahrnují."""
    with Image.open(foto) as im:
        obraz = np.asarray(ImageOps.exif_transpose(im).convert("RGB"))
    h, w = obraz.shape[:2]
    a, b = pas
    l, r = sloupce or (0, w)
    if not (0 <= a < b <= h and 0 <= l < r <= w and 0 <= prah <= 255):
        raise ValueError(f"Ověř meze výřezu v obraze {w} × {h} a práh 0–255.")
    maska = obraz[a:b, l:r, 2] < prah
    ok = maska.any(axis=0)
    if not ok.any():
        raise ValueError("Nenalezen žádný přechod. Změň práh nebo pás.")
    with open(vystup, "w", newline="", encoding="utf-8") as f:
        pis = csv.writer(f)
        pis.writerow(["x", "y"])
        pis.writerows(zip(np.arange(l, r)[ok], a + maska.argmax(axis=0)[ok]))
    print(f"Rozměry {w} × {h}, sloupců s přechodem {ok.sum()}. Ručně vyluč sloupy a překážky.")


def rozdil(foto, model):
    x, y = profil(foto)
    u, v = profil(model)
    spolecne, i, j = np.intersect1d(x, u, return_indices=True)
    if not len(spolecne):
        raise ValueError("Profily nemají společné sloupce.")
    chyba = np.abs(y[i] - v[j])
    return {
        "sloupce": len(chyba),
        "mae_px": float(chyba.mean()),
        "median_px": float(np.median(chyba)),
        "p90_px": float(np.percentile(chyba, 90)),
    }


def panorama(m, x, y, oko, od, do, krok, detail=False):
    """Největší výškový úhel po paprscích. Uchovej i úhlové sektory mimo pokrytí."""
    z = m.oko(x, y, oko)
    az = np.arange(0.0, 360.0, krok)
    d = np.linspace(
        od,
        do,
        min(3200 if detail else 650, max(50, int((do - od) / m.k * (1.5 if detail else 0.65)))),
    )[:, None]
    vrch = []
    for i in range(0, len(az), 128):
        a = np.radians(az[i : i + 128])
        xx, yy = x + d * np.sin(a), y + d * np.cos(a)
        zem = m.cti(m.z, xx, yy)
        pov = m.cti(m.p, xx, yy)
        h = np.where((pov - zem >= 1.6) & (pov - zem < 80), pov, zem)
        platne = np.isfinite(h)
        vys = np.where(platne, (h - z) / d - d / (2 * R), -np.inf).max(axis=0)
        vrch.append(np.where(platne.mean(axis=0) >= 0.95, vys, np.nan))
    return az, np.concatenate(vrch)


def prohledej(pan, x, y, w, h, smery, uhly):
    """Hrubé proložení posunu a náklonu, s penalizací odchylky sklonů."""
    az, svah = pan
    xc = x + 0.5 - w / 2
    mat = np.c_[np.ones_like(x), xc]
    pinv = np.linalg.pinv(mat).T
    nej = None
    for fov in uhly:
        f = w / (2 * np.tan(np.radians(fov / 2)))
        t = np.arctan(xc / f)
        a = smery[:, None] + np.degrees(t)
        model = h / 2 - 0.5 - f * np.interp(a, az, svah, period=360) / np.cos(t)
        chyba = y - model
        korekce = chyba @ pinv
        resid = chyba - korekce @ mat.T
        skore = np.mean(abs(resid), axis=1) + 0.28 * np.mean(abs(np.diff(resid, axis=1)), axis=1)
        skore += f * np.maximum(0, abs(korekce[:, 1]) - 0.08)
        if not np.isfinite(skore).any():
            continue
        i = np.nanargmin(skore)
        if nej is None or skore[i] < nej[0]:
            sklon, naklon = np.degrees(np.arctan([korekce[i, 0] / f, korekce[i, 1]]))
            nej = (skore[i], [smery[i], fov, sklon, naklon])
    return nej


def dolad(pan, x, y, w, h, puvodni, mez):
    """Zpětná projekce měřených bodů do světa, robustní doladění čtyř úhlů."""
    az, svah = pan

    def chyby(q):
        a, fov, p, l = np.radians(q)
        f = w / (2 * np.tan(fov / 2))
        u, v = (x + 0.5 - w / 2) / f, (y + 0.5 - h / 2) / f
        bok = u * np.cos(l) + v * np.sin(l)
        dolu = -u * np.sin(l) + v * np.cos(l)
        vpred = np.cos(p) + dolu * np.sin(p)
        smer = a + np.arctan2(bok, vpred)
        alfa = np.interp(np.degrees(smer), az, svah, period=360)
        e = f * (np.sin(p) - dolu * np.cos(p) - alfa * np.hypot(vpred, bok))
        return np.nan_to_num(e, nan=float(h))

    koef = np.array([mez, 6, 6, 3])
    lo = np.maximum(np.array(puvodni) - koef, [-np.inf, 5.01, -50, -20])
    hi = np.minimum(np.array(puvodni) + koef, [np.inf, 154.99, 50, 20])
    if (hi <= lo).any():
        return None
    vys = least_squares(
        chyby, np.clip(puvodni, lo, hi), bounds=(lo, hi), loss="soft_l1", f_scale=2, max_nfev=45
    )
    if np.max(np.abs(vys.fun)) >= h:
        return None
    return np.mean(np.abs(vys.fun)), vys.x


def hledej(model, body, mereni, rozmer, vystup, smery, uhly, dosah, oko, odstup, pocet, smer_z_csv):
    m = Model(model)
    u, v = profil(mereni)
    w, h = rozmer
    if len(u) < 8 or min(u) < 0 or max(u) >= w or min(v) < 0 or max(v) >= h:
        raise ValueError("Je potřeba alespoň 8 sloupců v mezích fotografie.")
    a, b, krok = smery
    if not (
        0 < dosah[0] < dosah[1]
        and 0.1 <= krok <= 30
        and 0 < b - a <= 360
        and 0 < pocet <= 100
        and odstup >= 0
        and min(uhly) > 5
        and max(uhly) < 155
    ):
        raise ValueError("Zkontroluj rozsah úhlů, počet výsledků a vzdálenosti.")
    vyber = np.linspace(0, len(u) - 1, min(len(u), 73)).round().astype(int)
    kandidati = []
    for r in nacti(body):
        x, y = float(r["x"]), float(r["y"])
        posun = float(r["azimut"]) if smer_z_csv else 0
        try:
            pan = panorama(m, x, y, oko, *dosah, min(1.0, krok / 2))
        except ValueError:
            continue
        best = prohledej(pan, u[vyber], v[vyber], w, h, np.arange(a, b, krok) + posun, uhly)
        if best:
            kandidati.append((best[0], x, y, best[1]))
    druhy = []
    for _, x, y, uhly0 in sorted(kandidati)[: max(8, pocet * 4)]:
        pan = panorama(m, x, y, oko, *dosah, 0.1, detail=True)
        res = dolad(pan, u, v, w, h, uhly0, max(2, krok))
        if res:
            druhy.append((res[0], x, y, list(res[1])))
    vybrane = []
    cesta = Path(vystup)
    cesta.mkdir(exist_ok=True, parents=True)
    for chyba, x, y, (az, fov, p, l) in sorted(druhy):
        if any(np.hypot(x - c["x"], y - c["y"]) <= odstup for c in vybrane):
            continue
        zaznam = dict(
            x=x, y=y, azimut=az % 360, fov=fov, sklon=p, naklon=l, oko=oko, dosah=dosah[1]
        )
        vybrane.append(dict(**zaznam, odchylka_px=round(chyba, 3), **pozice(x, y, az)))
        (cesta / f"kamera-{len(vybrane)}.json").write_text(
            json.dumps(zaznam, indent=2), encoding="utf-8"
        )
        if len(vybrane) == pocet:
            break
    if not vybrane:
        raise ValueError("Žádný úplný výhled. Zvětši výřez, zkrať dosah nebo ověř souřadnice.")
    with (cesta / "poradi.csv").open("w", newline="", encoding="utf-8") as f:
        pis = csv.DictWriter(f, fieldnames=list(vybrane[0]))
        pis.writeheader()
        pis.writerows(vybrane)
    print(f"Hrubě hodnoceno {len(kandidati)} stanovišť. Uloženo {len(vybrane)} variant v {cesta}.")


def hlavni():
    p = Prikaz(description=__doc__)
    cc = p.add_subparsers(dest="ukol", required=True, title="Operace")
    z = cc.add_parser("zmer", help="Najdi obzor podle modré složky.")
    z.add_argument("foto")
    z.add_argument("--pas", nargs=2, type=int, required=True, metavar=("SHORA", "DOLU"))
    z.add_argument("--prah", type=int, required=True, help="První pixel s B pod touto hodnotou.")
    z.add_argument("--sloupce", nargs=2, type=int, metavar=("OD", "DO"))
    z.add_argument("-o", "--vystup", required=True, help="CSV se sloupci x,y")
    r = cc.add_parser("porovnej", help="Změř chyby ve shodných sloupcích dvou CSV.")
    r.add_argument("foto", help="Měření CSV")
    r.add_argument("model", help="Profil CSV z teren.py")
    s = cc.add_parser("hledej", help="Seřaď kandidáty a dolaď kameru.")
    s.add_argument("model", help="NPZ z výškopisu")
    s.add_argument("body", help="CSV stanovišť x,y v S-JTSK")
    s.add_argument("mereni", help="CSV obzoru x,y v pixelech")
    s.add_argument("--rozmer", type=int, nargs=2, required=True, metavar=("SIRKA", "VYSKA"))
    s.add_argument(
        "--smery", type=float, nargs=3, default=(0, 360, 3), metavar=("OD", "DO", "KROK")
    )
    s.add_argument("--smer-z-csv", action="store_true", help="Přičti směr ze sloupce azimut.")
    s.add_argument(
        "--uhly", type=float, nargs="+", default=[42, 52, 62, 72, 82], help="Vodorovná zorná pole."
    )
    s.add_argument("--dosah", type=float, nargs=2, default=(25, 1800), metavar=("OD_M", "DO_M"))
    s.add_argument("--oko", type=float, default=1.6, help="Výška nad terénem v m.")
    s.add_argument("--odstup", type=float, default=25, help="Minimální rozestup výstupů v m.")
    s.add_argument("--pocet", type=int, default=5)
    s.add_argument("-o", "--vystup", required=True, help="Složka výsledků")
    args = vars(p.parse_args())
    ukol = args.pop("ukol")
    try:
        if ukol == "porovnej":
            print(json.dumps(rozdil(**args), indent=2))
        elif ukol == "zmer":
            zmer(**args)
        else:
            hledej(**args)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        p.error(f"Nelze zpracovat obzor. {exc}")


if __name__ == "__main__":
    hlavni()
