"""Vykresli film z časového plánu nebo zkontroluj kompozici sadou náhledů."""

import argparse
import json
import math
import subprocess as sp
import tempfile
from pathlib import Path

from obraz import Obraz
from PIL import Image, ImageOps
from skladba import render


def nahled(obraz, cil, casy):
    if not casy:
        casy = [(a + b) * 0.5 for a, b in zip(obraz.zac, obraz.zac[1:])]
    if any(not 0 <= t < obraz.zac[-1] for t in casy):
        raise ValueError("Časy náhledů musí ležet uvnitř filmu.")
    w, h = ImageOps.contain(Image.new("RGB", (obraz.w, obraz.h)), (640, 640)).size
    sloupce = min(3 if h > w else 2, len(casy))
    list_ = Image.new("RGB", (w * sloupce, h * math.ceil(len(casy) / sloupce)))
    for i, t in enumerate(casy):
        snimek = Image.fromarray(obraz.snimek(t)).convert("RGB")
        list_.paste(
            snimek.resize((w, h), Image.Resampling.LANCZOS),
            (w * (i % sloupce), h * (i // sloupce)),
        )
    list_.save(cil, quality=95)


def meta(text):
    return "".join(("\\" if c in "\\=#;" else "") + c for c in text.replace("\n", " "))


def kapitoly(obraz, cesta):
    plan = obraz.plan
    data = [
        ";FFMETADATA1",
        "title=" + meta(plan.get("title", "Geolokační film")),
        "comment=" + meta(plan.get("credits", "")),
    ]
    for i, sc in enumerate(obraz.sceny):
        a, b = obraz.zac[i : i + 2]
        nazev = (
            sc.get("chapter") or sc.get("title") or sc.get("kicker") or f"Záběr {i + 1}"
        )
        data += [
            "[CHAPTER]",
            "TIMEBASE=1/1000",
            f"START={round(1000 * a)}",
            f"END={round(1000 * b)}",
            "title=" + meta(nazev),
        ]
    cesta.write_text("\n".join(data) + "\n", encoding="utf-8")


def over(cesta, obraz, fps, n):
    info = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_chapters",
                "-of",
                "json",
                str(cesta),
            ]
        )
    )
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    zvuk = next(s for s in info["streams"] if s["codec_type"] == "audio")
    if (
        video["width"] != obraz.w
        or video["height"] != obraz.h
        or int(video["nb_frames"]) != n
        or abs(float(zvuk["duration"]) - n / fps) > max(0.04, 1 / fps)
        or len(info["chapters"]) != len(obraz.sceny)
    ):
        raise ValueError("Nesouhlasí exportované rozměry, snímky, zvuk nebo kapitoly.")
    sp.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(cesta),
            "-map",
            "0:v",
            "-map",
            "0:a",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )


def film(obraz, cil, wav=None):
    plan = obraz.plan
    fps = plan.get("fps", 30)
    n = round(fps * plan["duration"])
    if n < 1 or any((b - a) * fps < 0.99999 for a, b in zip(obraz.zac, obraz.zac[1:])):
        raise ValueError("Každá scéna potřebuje alespoň jeden snímek.")
    with tempfile.TemporaryDirectory(dir=cil.parent) as adresar:
        tmp = Path(adresar)
        zvuk = tmp / "hudba.wav"
        if plan.get("audio"):
            # Vlastní hotový mix. Bez automatického opakování hudby nebo změny tempa.
            zvuk = obraz.slozka / plan["audio"]
            if wav:
                raise ValueError("Pro přiložené audio vynech --wav.")
        else:
            render(plan, zvuk)
        vystup = tmp / "film.mp4"
        kapitoly(obraz, tmp / "kapitoly.txt")
        args = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{obraz.w}x{obraz.h}",
            "-r",
            str(fps),
            "-i",
            "pipe:0",
            "-i",
            str(zvuk),
            "-f",
            "ffmetadata",
            "-i",
            str(tmp / "kapitoly.txt"),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-map_metadata",
            "2",
            "-map_chapters",
            "2",
            "-map_metadata:s:a",
            "-1",
            "-af",
            f"apad,atrim=duration={n / fps:.9f}",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-vf",
            "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "17",
            "-g",
            str(2 * fps),
            "-force_key_frames",
            "chapters",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            str(vystup),
        ]
        with sp.Popen(args, stdin=sp.PIPE) as proces:
            for i in range(n):
                proces.stdin.write(memoryview(obraz.snimek(i / fps)))
            proces.stdin.close()
            if proces.wait():
                raise RuntimeError("FFmpeg nedokončil export.")
        over(vystup, obraz, fps, n)
        if wav:
            import shutil

            shutil.copyfile(zvuk, wav)
        vystup.replace(cil)
        print(
            f"{cil} · {n / fps:.3f} s · {obraz.w} × {obraz.h} · {n} snímků · {len(obraz.sceny)} kapitol"
        )


def hlavni():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("cil", type=Path, help="Film MP4 nebo list náhledů PNG/JPG")
    p.add_argument("--at", nargs="+", type=float, help="Časy náhledů od začátku filmu")
    p.add_argument("--wav", type=Path, help="Uložit také syntetizovanou stopu do WAV")
    args = p.parse_args()
    try:
        for cesta in (args.cil, args.wav):
            if cesta is not None:
                if cesta.exists():
                    p.error(f"Soubor {cesta} už existuje. Použij nové jméno.")
                cesta.parent.mkdir(parents=True, exist_ok=True)
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        if any(
            not isinstance(d, int) or d < 2 or d % 2
            for d in plan.get("size", [1920, 1080])
        ):
            p.error("Oba rozměry musí být sudá kladná čísla.")
        if (
            not isinstance(plan.get("fps", 30), int)
            or not 1 <= plan.get("fps", 30) <= 120
        ):
            p.error("fps musí být celé číslo mezi 1 a 120.")
        obraz = Obraz(plan, args.plan.resolve().parent)
        if args.cil.suffix.lower() in (".png", ".jpg", ".jpeg") and not args.wav:
            nahled(obraz, args.cil, args.at)
        elif args.cil.suffix.lower() == ".mp4" and not args.at:
            if args.wav and args.wav.suffix.lower() != ".wav":
                p.error("Samostatná hudba potřebuje příponu .wav.")
            film(obraz, args.cil, args.wav)
        else:
            p.error("Použij MP4 s případným --wav nebo PNG/JPG s případným --at.")
    except (ValueError, TypeError, KeyError, OSError, sp.SubprocessError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    hlavni()
