"""Přečti technické údaje a připrav pracovní kopii snímku bez metadat."""

if __package__:
    from .rozhrani import Prikaz
else:
    from rozhrani import Prikaz

import json
from pathlib import Path

from PIL import Image, ImageOps


def zpracuj(foto, vystup=None, vyrez=None):
    if vystup and foto.resolve() == vystup.resolve():
        raise ValueError("Pracovní kopie nesmí přepsat zdroj.")
    if vyrez and not vystup:
        raise ValueError("Pro výřez zvol cestu k pracovní kopii -o.")
    with Image.open(foto) as soubor:
        exif = soubor.getexif()
        fotoaparat = exif.get_ifd(34665)
        gps = exif.get_ifd(34853)
        im = ImageOps.exif_transpose(soubor).convert("RGB")
        info = {
            "rozmery_po_otoceni": im.size,
            "cas_expozice_exif": fotoaparat.get(36867),
            "posun_utc_exif": fotoaparat.get(36881),
            "ohnisko_mm": fotoaparat.get(37386),
            "ekvivalent_35_mm": fotoaparat.get(41989),
            "obsahuje_polohu": 2 in gps and 4 in gps,
        }
        if vyrez:
            x, y, u, v = vyrez
            if not (0 <= x < u <= im.width and 0 <= y < v <= im.height):
                raise ValueError("Ořez přesahuje snímek nebo nemá kladnou plochu.")
            im = im.crop(vyrez)
        if vystup:
            if vystup.suffix.lower() not in (".png", ".jpg", ".jpeg"):
                raise ValueError("Pracovní kopii ulož jako PNG nebo JPEG.")
            vystup.parent.mkdir(parents=True, exist_ok=True)
            im.info.clear()
            im.save(vystup, quality=98, subsampling=0)
        info.update(rozmery_pracovni=im.size, vyrez=vyrez)
        return info


if __name__ == "__main__":
    p = Prikaz(description=__doc__)
    p.add_argument("foto", type=Path)
    p.add_argument(
        "--vyrez",
        nargs=4,
        type=int,
        metavar=("LEVA", "HORNI", "PRAVA", "DOLNI"),
        help="Pravý a spodní okraj je vně výřezu. Měř po otočení podle EXIF.",
    )
    p.add_argument(
        "-o", "--vystup", type=Path, help="PNG nebo JPEG bez EXIF, jinak jen vypíše údaje."
    )
    try:
        print(
            json.dumps(zpracuj(**vars(p.parse_args())), indent=2, default=str, ensure_ascii=False)
        )
    except (OSError, ValueError) as exc:
        p.error(f"Nelze přečíst snímek. {exc}")
