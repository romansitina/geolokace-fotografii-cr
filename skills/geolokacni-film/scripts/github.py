"""Vytvoř místní kopii filmu pro přehrávání v GitHub README."""

import argparse
import json
import math
import subprocess as sp
import tempfile
from pathlib import Path

LIMIT = 9_500_000  # bajty včetně zvuku a kontejneru MP4
AAC = 128  # kbit/s
FFMPEG = ["ffmpeg", "-nostdin", "-v", "error", "-xerror"]


def udaje(cesta):
    data = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-of",
                "json",
                "-show_format",
                "-show_streams",
                "-show_chapters",
                str(cesta),
            ]
        )
    )
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    zvuk = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    if not video or not zvuk:
        raise ValueError("Použij hotový film s obrazem a zvukem.")
    delka = float(video["duration"])
    if not math.isfinite(delka) or delka <= 0:
        raise ValueError("Neznámá délka videa.")
    nazvy = [c.get("tags", {}).get("title", "") for c in data["chapters"]]
    return video, zvuk, nazvy, data["format"].get("tags", {})


def over(cesta, delka, kapitoly):
    v, a, seznam, _ = udaje(cesta)
    if (
        (v["width"], v["height"], v["pix_fmt"]) != (1280, 720, "yuv420p")
        or (v["codec_name"], v["avg_frame_rate"]) != ("h264", "30/1")
        or (a["codec_name"], a["channels"]) != ("aac", 2)
        or abs(int(v["nb_frames"]) - 30 * delka) > 1
        or abs(float(a["duration"]) - delka) > 0.04
        or seznam != kapitoly
    ):
        raise ValueError("Nesouhlasí obraz, zvuk, počet snímků nebo kapitoly.")
    sp.run(
        [
            *FFMPEG,
            "-i",
            str(cesta),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )


def export(zdroj, cil):
    if cil.suffix.lower() != ".mp4":
        raise ValueError("Výstup potřebuje příponu .mp4.")
    if cil.exists() or cil.is_symlink():
        raise ValueError(f"Soubor {cil} už existuje. Použij nové jméno.")
    zdroj = zdroj.resolve()
    v, _, kapitoly, tagy = udaje(zdroj)
    delka = float(v["duration"])
    # Rezerva pro tabulky MP4 a odchylku od cílového toku.
    tok = min(6000, int(0.975 * LIMIT * 8 / (1000 * delka)) - AAC)
    filtr = (
        f"fps=30,trim=end_frame={round(delka * 30)},"
        "scale=1280:720:flags=lanczos:force_original_aspect_ratio=decrease:"
        "force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p"
    )
    # Ponech názvy kapitol a autorství, vynech např. GPS původní nahrávky.
    metadata = ["-map_metadata:g", "-1", "-map_metadata:s", "-1", "-map_chapters", "0"]
    for k in ("title", "artist", "copyright", "comment"):
        if k in tagy:
            metadata += ["-metadata", f"{k}={tagy[k]}"]
    cil.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cil.parent) as adresar:
        kopie = Path(adresar) / "film.mp4"
        for _ in range(3):
            if tok <= 0:
                break
            obraz = [
                *FFMPEG,
                "-i",
                str(zdroj),
                "-map",
                "0:v:0",
                "-vf",
                filtr,
                "-c:v",
                "libx264",
                "-b:v",
                f"{tok}k",
                "-g",
                "60",
                "-passlogfile",
                str(Path(adresar) / "prubeh"),
            ]
            if kapitoly:
                obraz += ["-force_key_frames", "chapters"]
            sp.run([*obraz, "-pass", "1", "-an", "-f", "null", "-"], check=True)
            sp.run(
                [
                    *obraz,
                    "-pass",
                    "2",
                    "-map",
                    "0:a:0",
                    *metadata,
                    "-af",
                    f"apad,atrim=duration={delka:.9f}",
                    "-ac",
                    "2",
                    "-ar",
                    "48000",
                    "-c:a",
                    "aac",
                    "-b:a",
                    f"{AAC}k",
                    "-movflags",
                    "+faststart",
                    str(kopie),
                ],
                check=True,
            )
            velikost = kopie.stat().st_size
            if velikost <= LIMIT:
                over(kopie, delka, kapitoly)
                # Ani souběžný export nesmí přepsat starší verzi.
                cil.hardlink_to(kopie)
                print(f"{cil} · {delka:.3f} s · 1280 × 720 · 30 fps · {velikost} bajtů")
                return
            kopie.unlink()
            tok -= math.ceil((velikost - 0.96 * LIMIT) * 8 / (1000 * delka))
    raise ValueError("Kopie se nevešla do 9,5 MB. Pro README zkus kratší střih.")


def hlavni():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("zdroj", type=Path, help="Hotový film MP4 se zvukem")
    p.add_argument("cil", type=Path, help="Nová kopie MP4 pro README")
    args = p.parse_args()
    try:
        export(args.zdroj, args.cil)
    except (ValueError, KeyError, OSError, sp.SubprocessError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    hlavni()
