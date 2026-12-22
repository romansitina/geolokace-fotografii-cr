"""Připrav křivky a svislé odchylky pro animaci obzoru v pořadí vstupních variant."""

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np


def sloupce(soubor, sirka):
    """Prázdná y a vynechané sloupce zůstanou mezerami, i uprostřed křivky."""
    vysledek = np.full(sirka, np.nan)
    with soubor.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not r["y"]:
                continue
            x, y = float(r["x"]), float(r["y"])
            if not (x.is_integer() and 0 <= x < sirka and np.isfinite(y)):
                raise ValueError(
                    f"{soubor} vyžaduje celočíselná x od 0 do {sirka - 1} a platná y."
                )
            if np.isfinite(vysledek[int(x)]):
                raise ValueError(f"{soubor} obsahuje dvě měření ve sloupci {x}.")
            vysledek[int(x)] = y
    return vysledek


def rada(y):
    return [float(v) if np.isfinite(v) else None for v in y]


def sestav(geo, mereni, varianty, rozmer, model):
    w, h = rozmer
    if w <= 0 or h <= 0:
        raise ValueError("Rozměry fotografie musí být kladné.")
    foto = sloupce(mereni, w)
    if np.any((foto < 0) | (foto >= h)):
        raise ValueError("Měřený obzor leží mimo fotografii.")
    mrizka = None
    profily = []
    for i, cesta in enumerate(varianty, 1):
        if cesta.suffix.lower() == ".json":
            if model is None:
                raise ValueError("Pro kameru JSON je potřeba výškopis --model.")
            if mrizka is None:
                skripty = geo / "scripts"
                if not (skripty / "teren.py").is_file():
                    raise ValueError(
                        "Volbou --geo zadej složku skillu geolokace-fotografii-cr."
                    )
                sys.path.insert(0, str(skripty.resolve()))
                import teren

                mrizka = teren.Model(model)
            kamera = json.loads(cesta.read_text(encoding="utf-8-sig"))
            y = teren.projekce(mrizka, kamera, w, h)[0]
        elif cesta.suffix.lower() == ".csv":
            y = sloupce(cesta, w)
        else:
            raise ValueError(f"{cesta} musí být kamera JSON nebo profil CSV.")
        platne = np.isfinite(foto) & np.isfinite(y)
        if not platne.any():
            raise ValueError(f"{cesta} nemá s měřením společné sloupce.")
        mae = float(np.mean(np.abs(foto[platne] - y[platne])))
        profily.append(
            {"label": f"Bod {i}", "y": rada(y), "mae": mae, "count": int(platne.sum())}
        )
    return {
        "width": w,
        "height": h,
        "x": list(range(w)),
        "observed": rada(foto),
        "profiles": profily,
    }


def hlavni():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "mereni", type=Path, help="Očištěný obzor z fotky v CSV se sloupci x,y"
    )
    p.add_argument(
        "varianty", nargs="+", type=Path, help="Kamery JSON nebo profily CSV"
    )
    p.add_argument(
        "--rozmer", type=int, nargs=2, required=True, metavar=("SIRKA", "VYSKA")
    )
    p.add_argument("--model", type=Path, help="Výškopis NPZ pro projekci kamer")
    soused = Path(__file__).resolve().parents[2] / "geolokace-fotografii-cr"
    p.add_argument(
        "--geo", type=Path, default=soused, help="Kořen skillu geolokace-fotografii-cr"
    )
    p.add_argument("-o", "--vystup", type=Path, required=True, help="Výsledný JSON")
    volby = vars(p.parse_args())
    vystup = volby.pop("vystup")
    try:
        data = sestav(**volby)
        vystup.write_text(
            json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf-8"
        )
    except (ValueError, KeyError, TypeError, OSError, ImportError) as exc:
        p.error(f"Nelze sestavit profily. {exc}")


if __name__ == "__main__":
    hlavni()
