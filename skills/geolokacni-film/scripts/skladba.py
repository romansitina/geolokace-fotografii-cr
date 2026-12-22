"""Původní filmová hudba a ruchy. Vše vzniká syntézou, bez samplů.

python skladba.py film.json hudba.wav
Časy jsou v sekundách od začátku filmu, i když se změní bpm.
"""

import argparse
import itertools
import json
import re
from pathlib import Path

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

SR = 44100
TAU = np.pi * 2


def time(d):
    return np.arange(round(d * SR)) / SR


def ease(x):
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(x, 0, 1))


def unit(x):
    return x / np.sqrt(np.mean(x**2) + 1e-12)


def filtered(x, cut, kind="low", order=2):
    sos = signal.butter(order, cut, kind, output="sos", fs=SR)
    return signal.sosfilt(sos, x, axis=0).astype("f4")


def put(out, at, voice, volume, pan=0):
    """Mono s konstantním výkonem. Ořízni doběh přesně na hranici scény."""
    i = round(at * SR)
    a, b = max(0, i), min(i + len(voice), len(out))
    if a < b:
        out[a:b] += voice[a - i : b - i, None] * (volume * np.sqrt([1 - pan, 1 + pan]))


def root(key):
    if not re.fullmatch(r"[A-G][#b]?", key):
        raise ValueError("key musí být název tónu jako D, F# či Bb")
    offset = "C D EF G A B".index(key[0]) + key.count("#") - key.count("b")
    return 32.7032 * 2 ** (((offset + 1) % 12 - 1) / 12)


def growl(phase, t, u, mode):
    """Pohyb rezonančních pásem formuje samohlásky. Nuluje se až po celé frázi."""
    gate = mode == "g"
    vowel = (
        ease((u % 1) / 0.09) * ease((1 - u % 1) / 0.88)
        if gate
        else np.sin(np.pi * (u + 0.09)) ** 2
    )
    mod = np.sin(2 * phase + 0.6 * np.sin(phase * 3.01))
    x = np.sin(3 * phase + (0.7 + 1.8 * vowel) * mod)
    x += 0.69 * np.sin(4 * phase + 1.3 * np.sin(5.015 * phase))
    x += 0.51 * np.sin(7 * phase - 4.7 * t + 2.4 * np.sin(3 * phase + vowel))
    if mode == "s":
        x += np.sin(16.73 * phase + mod) + 0.58 * np.sin(34.15 * phase - mod)
    x = filtered(np.tanh(x * 2.5), 107, "high", 4)

    # Proměnný filtr ve spektru. Překryv oken omezuje skoky při rychlém tikání.
    size = 1024
    f, frames, z = signal.stft(x, SR, nperseg=size, noverlap=3 * size // 4)
    v = np.interp(frames, t, vowel)
    f = f[:, None]

    def peak(center, width):
        return 1 / (1 + 1j * (f - center) / width) ** 2

    h = 0.32 + peak(335 + 158 * v, 149)
    if gate:
        h += 2.6 * peak(455 + 714 * v, 176) + 1.2 * peak(1050 + 888 * v, 263)
        envelope = 0.1 + 0.9 * ease((u % 1) / 0.054) * ease((0.85 - u % 1) / 0.42)
    elif mode == "s":
        h += 2.2 * peak(1030 + 190 * v, 119) + 1.9 * peak(2860 - 713 * v, 157)
        envelope = 0.38 + 0.72 * np.exp(-5 * t)
    else:
        h += 2.1 * peak(890 - 302 * v, 138) + 2.85 * peak(950 + 589 * v, 196)
        h += 1.3 * peak(2130 - 629 * v, 240)
        h *= 1 - 0.83 / (1 + 1j * (f - 413 - 530 * v) / 120)
        envelope = 0.62 + 0.38 * vowel
    _, mouth = signal.istft(z * h, SR, nperseg=size, noverlap=3 * size // 4)
    body = unit(filtered(x, 317))
    voice = np.tanh(0.94 * body + 1.42 * unit(filtered(mouth[: len(t)], 169, "high")))
    voice = filtered(voice, (103, 3100 if mode != "s" else 4140), "bandpass", 4)
    return unit(voice * envelope)


class Section:
    """Jeden hudební úsek až po další drop nebo zlom, s vlastním taktem a dozvukem."""

    def __init__(self, count, rng, hz, beat, intensity, piano=False):
        self.rng, self.hz, self.beat, self.energy = rng, hz, beat, intensity
        self.piano = piano
        self.mix = np.zeros((count, 2), "f4")
        self.tail = np.zeros_like(self.mix)
        self.duck = np.ones(count, "f4")
        self.length = count / SR
        self.variation = int(self.rng.integers(6))
        self.atmosphere = self.rng.choice((29, 34, 36, 38))

    def noise(self, t, lo, hi):
        return unit(filtered(self.rng.normal(size=len(t)), (lo, hi), "bandpass"))

    def drum(self, at, kind, gain):
        t = time(0.4)
        if kind == "kick":
            p = TAU * (
                49 * t + 1.77 * (1 - np.exp(-43 * t)) + 1.31 * (1 - np.exp(-242 * t))
            )
            y = np.tanh(
                2.4
                * np.sin(p)
                * np.interp(t, [0, 0.08, 0.19, 0.32], [1, 0.84, 0.35, 0])
            )
            y += self.noise(t, 2300, 8810) * 0.46 * np.exp(-247 * t)
            put(self.mix, at, y * ease(t / 0.00045), 0.66 * gain)
        else:
            p = TAU * (
                181 * t + 0.73 * (1 - np.exp(-127 * t)) + 0.15 * (1 - np.exp(-1730 * t))
            )
            y = (
                np.sin(p) + 0.31 * np.sin(1.71 * p) + 0.22 * np.sin(2.25 * p)
            ) * np.exp(-19 * t)
            y += (
                self.noise(t, 1220, 10320)
                * np.exp(-15 * t)
                * (0.28 + 0.51 * ease(t / 0.028))
            )
            z = self.noise(t, 900, 6120)
            for a in (0, 0.009, 0.019, 0.032):
                y += (
                    0.35
                    * z
                    * ease((t - a) / 0.001)
                    * np.exp(-110 * np.maximum(t - a, 0))
                )
            y = np.tanh(3.12 * y) * ease(t / 0.00046) * ease((0.4 - t) / 0.048)
            put(self.mix, at, y, 0.69 * gain)
            put(self.tail, at, y, 0.26 * gain)
            put(self.mix, at + self.beat * 0.75, filtered(y, 3400), 0.097 * gain, -0.58)
        i = round(at * SR)
        count = min(len(self.mix) - i, round(0.207 * SR))
        if count > 0 and i >= 0:
            curve = 1 - min(1, gain) * (1 - ease((t[:count] - 0.035) / 0.172))
            self.duck[i : i + count] = np.minimum(self.duck[i : i + count], curve)

    def bass(self, at, note, d, mode, cycles, level):
        t = time(d)
        hz = self.hz * 2 ** (note / 12)
        u = cycles * t / d
        p = TAU * (hz * t + 0.078 * (1 - np.exp(-104 * t)))
        sub = np.tanh(
            1.4 * (np.sin(p) + 0.19 * np.sin(2 * p + 0.24) + 0.065 * np.sin(3 * p))
        )
        high = growl(p, t, u, mode)
        if level < 0.85:
            high = filtered(high, 1210, order=3)
        env = ease(t / 0.008) * ease((d - t) / 0.021)
        i = round(at * SR)
        count = min(len(t), len(self.duck) - i)
        if count <= 0:
            return
        duck = self.duck[i : i + count]
        y = 0.53 * sub[:count] * duck + 0.207 * high[:count] * (0.35 + 0.65 * duck)
        put(self.mix, at, y * env[:count], level)
        put(self.tail, at, high * env, 0.025 * level)

    def dub(self, at, index, full):
        q = self.beat / 4
        gain = (0.70 + 0.32 * self.energy) * (1 if full else 0.67)
        kicks = ((0, 6, 11), (0, 3, 10, 14), (0, 6, 12), (0, 5, 11))[index % 4]
        for j in kicks if full else kicks[:2]:
            self.drum(at + j * q, "kick", gain * (1.09 if j == 0 else 0.87))
        self.drum(at + 8 * q, "snare", 1.08 * gain)
        for j in (
            (0, 3, 4, 6, 7, 10, 13, 14, 15.5) if index % 2 else (0, 2, 5, 6, 10, 12, 14)
        ):
            if not full and j in (0, 4, 5, 6, 12, 14):
                continue
            t = time(0.234)
            y = self.noise(t, 6720, 14700) * ease(t / 0.00067)
            y *= np.exp(-t * (23 if j in (2, 6, 13) else 69))
            put(
                self.mix,
                at + j * q + 0.007 * (j % 2),
                np.tanh(y),
                0.116 * gain,
                0.5 * np.sin(j * 3),
            )

        # Začátek a délka v šestnáctinách, půltóny, rejstřík, počet vln.
        riffs = (
            (
                (0, 6, 0, "a", 2),
                (6, 2, 0, "s", 1),
                (10, 4, 0, "g", 2),
                (14, 2, 3, "s", 1),
            ),
            (
                (0, 3, 0, "g", 1),
                (3, 5, 0, "a", 1),
                (9, 2, 0, "s", 1),
                (12, 4, -2, "g", 3),
            ),
            ((0, 6, 3, "a", 2), (6, 2, 0, "s", 1), (10, 5, 2, "g", 2)),
            ((0, 5, 0, "a", 1), (5, 3, 0, "g", 2), (9, 6.6, 0, "a", 3)),
            (
                (0, 3, 0, "g", 1),
                (3, 3, 0, "g", 1),
                (6, 2, 2, "s", 1),
                (10, 5, 0, "a", 1),
            ),
            (
                (0, 5, -2, "a", 2),
                (5, 2, 3, "s", 1),
                (9, 4, 5, "g", 2),
                (13, 2.5, 0, "a", 1),
            ),
        )
        if full:
            phrase, position = divmod(index, 8)
            notes = riffs[(position + self.variation + 3 * phrase) % len(riffs)]
            if position == 7:
                notes = notes[:2]  # Krátká pauza před návratem hlavního motivu.
        elif index % 4 == 3:
            notes = ((0, 8, 3, "a", 2), (11, 4, 0, "s", 1))
        elif index % 2:
            notes = ((0, 6, 0, "g", 2), (11, 5, -2, "a", 1))
        else:
            notes = ((0, 8, 0, "a", 1), (10, 4, 0, "g", 2))
        for j, width, note, mode, cycles in notes:
            if at + j * q < self.length - 0.042:
                self.bass(at + j * q, note, width * q - 0.008, mode, cycles, gain)

    def felt(self, at, note, d, volume):
        """Plstěné kladívko a dvě mírně rozladěné struny s tuhostí."""
        t = time(d + 0.82)
        hz = self.hz * 2 ** (note / 12)
        y = np.zeros_like(t)
        detune = self.rng.uniform(0.0006, 0.0014)
        for k, weight in enumerate(
            (1, 0.52, 0.24, 0.14, 0.092, 0.064, 0.046, 0.026, 0.014, 0.009), 1
        ):
            p = TAU * hz * k * np.sqrt(1 + 0.000086 * k * k) * t
            pair = 0.66 * np.sin(p + 0.27 * k) + 0.34 * np.sin(
                p * (1 + detune) + 0.32 * k
            )
            rate = (0.62 + hz * 0.00046) * (1 + 0.29 * (k - 1) ** 1.29)
            decay = 0.68 * np.exp(-1.7 * rate * t) + 0.32 * np.exp(-0.47 * rate * t)
            y += weight * pair * decay * ease(t * (95 + 70 * k))
        y += 0.047 * self.noise(t, 121, 858) * np.exp(-46 * t) * ease(t / 0.002)
        y *= np.exp(-8.8 * np.maximum(t - d, 0))
        pan = np.clip((note - 29) / 39, -0.54, 0.54)
        put(self.mix, at, y, volume, pan)
        put(self.tail, at, y, volume * 0.48, pan)

    def bow(self, at, note, d, gain):
        t = time(d)
        env = ease(t / min(0.97, d * 0.31)) * ease((d - t) / (d * 0.42))
        for side in (-1, 1):
            hz = (
                self.hz
                * 2 ** (note / 12)
                * (1 + side * self.rng.uniform(0.00053, 0.00154))
            )
            p = (
                TAU * hz * t
                + 0.054 * np.sin(TAU * 4.67 * t + side)
                + 0.28 * np.sin(TAU * 0.23 * t - side)
            )
            y = (
                np.sin(p)
                + 0.32 * np.sin(p * 2 + 1.5)
                + 0.18 * np.sin(p * 3 + 0.4)
                + 0.069 * np.sin(p * 5 + 2)
            )
            y += 0.045 * self.noise(t, 590, 1670)
            put(self.mix, at, y * env, gain, 0.83 * side)

    def keys(self, at, index, full, closing):
        # Opěrné tóny, melodie i rytmus pravé ruky se mění s frází.
        phrases = (
            (12, 19, 27, 38, 36),
            (8, 15, 24, 31, 34),
            (5, 12, 20, 27, 31),
            (10, 17, 26, 34, 29),
            (15, 22, 31, 39, 38),
            (8, 15, 27, 32, 31),
        )
        patterns = (
            (0, 1, 2, 3, 0, 4, 5, 3),
            (0, 2, 3, 4, 1, 0, 5, 3),
            (0, 4, 1, 3, 2, 1, 5, 3),
        )
        pattern = patterns[self.variation % len(patterns)]
        low, fifth, a, b, c = phrases[0 if closing else pattern[index % 8]]
        beat = self.beat
        gain = (0.56 + 0.48 * self.energy) * (1.22 if full else 0.91)
        if not self.piano:
            self.bow(at - 0.37 * beat, low + 12, beat * 5.49, 0.053 * gain)
            self.bow(at - 0.24 * beat, fifth + 12, beat * 5.09, 0.031 * gain)
        # Závěr nech doznít v tónice.
        line = [(0, low, 0.32), (0.18, fifth, 0.215), (0.38, a, 0.38)]
        if full:
            line.extend(
                [
                    (1.49, b, 0.34),
                    (2, a, 0.22),
                    (2.51, c, 0.30),
                    (3.53, fifth + 12, 0.23),
                ]
            )
        elif not closing:
            line.extend([(2.39, b, 0.32), (3.13, c, 0.29)])
        elif self.length - at > 2.4 * beat:
            line.append((1.91, 36, 0.34))
        for j, note, level in line:
            if at + j * beat > self.length - 0.73 and j != 0:
                continue
            delay = 0 if j == 0 else self.rng.uniform(-0.015, 0.015)
            self.felt(at + j * beat + delay, note, beat * (4 - j * 0.77), level * gain)

    def build(self, electronic):
        d = min(self.length, self.beat * (8 if electronic else 4))
        if d < 0.31:
            return
        t = time(d)
        for p in (-1, 1):
            y = self.noise(t, 610, 2010) * 0.62 + self.noise(t, 3600, 11600) * 0.36
            y *= ease(t / d) ** 2 * ease((d - t) / 0.18)
            put(self.mix, self.length - d, y, 0.068 if electronic else 0.011, 0.81 * p)
        if electronic:
            for j in (20, 16, 12, 10, 8, 6, 5, 4, 3.5, 3, 2.5):
                at = self.length - j * self.beat / 4
                if at >= self.length - d:
                    self.drum(at, "snare", (0.53 - 0.015 * j) * self.energy)

    def arrange(self, electronic, state, next_state, notes=None):
        full = state == "drop"
        if electronic and full:
            t = time(2.4)
            put(
                self.mix,
                0,
                self.noise(t, 1500, 12800) * ease(t / 0.006) * np.exp(-3.1 * t),
                0.094,
            )
        if notes is not None:
            for at, note, d, g in notes:
                if not (
                    0 <= at < self.length
                    and 0 < d <= 60
                    and 0 <= note <= 72
                    and 0 < g <= 1
                ):
                    raise ValueError(
                        "Chybný čas, výška, trvání nebo síla tónu v notes."
                    )
                self.felt(at, note, d, g)
        for i, at in enumerate(
            np.arange(0, self.length, 4 * self.beat) if notes is None else ()
        ):
            if i and self.length - at < (0.2 if electronic else 0.79):
                break
            if electronic and (full or (state == "intro" and i > 0)):
                self.dub(at, i, full)
                if i % 2 == 0:
                    self.felt(
                        at + 0.027,
                        36 if i % 4 == 0 else self.atmosphere,
                        self.beat * 3,
                        0.17,
                    )
                    self.bow(at - 0.13, self.atmosphere, self.beat * 8, 0.013)
                    self.bow(at, 24, self.beat * 8, 0.023)
            else:
                if electronic and state == "intro":
                    self.bass(at, 0, self.beat * 3.47, "a", 1, 0.48)
                    self.bow(at, 24, self.beat * 6.37, 0.034)
                    self.felt(at + 0.058, 24, self.beat * 5.7, 0.191)
                    self.felt(at + 0.2, self.atmosphere, self.beat * 4.4, 0.116)
                    continue
                self.keys(
                    at,
                    i,
                    full,
                    next_state == "end" and self.length - at <= 4 * self.beat,
                )
        if next_state == "drop" and not self.piano:
            self.build(electronic)
        # Krátký široký prostor pro rytmus, delší dozvuk pro klavír.
        room = 0.95 if electronic and state != "break" else 4.1
        t = time(room)
        for c in (0, 1):
            ir = (
                self.noise(t, 180, 5670)
                * np.exp(-6 * t / room)
                * ease((t - 0.012) / 0.023)
            )
            ir /= np.linalg.norm(ir)
            send = 0.67 * self.tail[:, c] + 0.33 * self.tail[:, 1 - c]
            self.mix[:, c] += signal.oaconvolve(send, ir)[: len(send)]
        fade = {"end": 1.91, "drop": 0.29, "break": 0.081}[next_state]
        if not electronic:
            fade = max(fade, 1.07)
        n = min(len(self.mix) // 2, round(SR * fade))
        if n:
            self.mix[-n:] *= ease(np.linspace(1, 0, n))[:, None]
        # Nech rezervu pro nástup. Ani tikání nemusí bojovat s plnou hlasitostí.
        if state == "intro":
            self.mix *= np.linspace(0.59, 0.93, len(self.mix), dtype="f4")[:, None]
        if state == "break":
            self.mix *= 0.63
        return self.mix


def marks(music, duration):
    """První nástup a klidný závěr jsou výchozí. Prázdný seznam je vypne."""
    points = {}
    if "drops" not in music and "breaks" not in music:
        points = {0.3 * duration: "drop", 0.9 * duration: "break"}
    for kind in ("drop", "break"):
        for t in music.get(kind + "s", []):
            if not 0 <= t < duration or t in points:
                raise ValueError(f"Zlom {t} s je mimo film nebo se překrývá s jiným.")
            points[t] = kind
    points.setdefault(0, "intro")
    points[duration] = "end"
    return sorted(points.items())


def ticks(plan):
    """Globální úseky a lokální změny počtu kroků převeď na čas filmu."""
    yield from plan.get("music", {}).get("ticks", [])
    for scene in plan.get("scenes", []):
        if scene.get("ticks"):
            for start, stop, hz in scene.get("rates", []):
                yield scene["start"] + start, scene["start"] + stop, hz


def details(mix, plan, rng):
    """Samostatná stopa značek a kroků, bez posunu při změně hudebního tempa."""
    music = plan.get("music", {})
    duration = len(mix) / SR
    t = time(0.092)

    def tap(at, hz, gain, pan):
        p = TAU * hz * t
        noise = unit(filtered(rng.normal(size=len(t)), (810, 5820), "bandpass"))
        y = np.sin(p) * np.exp(-92 * t) + 0.41 * np.sin(1.54 * p) * np.exp(-117 * t)
        y += 0.86 * noise * np.exp(-144 * t) + 0.43 * np.sin(0.43 * p) * np.exp(-64 * t)
        put(
            mix,
            at,
            np.tanh(y) * ease(t / 0.00047) * ease((0.092 - t) / 0.009),
            gain,
            pan,
        )

    for at in music.get("hits", []):
        if not 0 <= at < duration:
            raise ValueError(f"Značka {at} s je mimo film.")
        tap(at, 447, 0.36, -0.21)
        tap(at + 0.021, 813, 0.25, 0.31)
    for start, stop, hz in ticks(plan):
        if not (0 <= start < stop <= duration + 0.5 / SR and 0 < hz <= 120):
            raise ValueError("Tikání potřebuje [začátek, konec, frekvence do 120 Hz].")
        for j in range(int(np.ceil((stop - start) * hz - 1e-8))):
            at = start + j / hz
            accent = j % max(1, round(hz)) == 0
            freq = 450 if accent else 690 + 34 * hz + rng.uniform(-122, 122)
            gain = (
                0.49 * hz ** (-0.14) * (1 if accent else 0.68 if j % 3 == 0 else 0.44)
            )
            pan = 0.49 * np.sin(2.83 * at)
            tap(at, freq, gain, pan)
            if hz < 18 and j % 3 == 0:
                tap(at + 0.038, 717, gain * 0.39, -pan)


def render(plan, wav_path):
    """Sestav hudbu přímo z plánu filmu, bez knihoven vzorků či externích služeb."""
    d = float(plan["duration"])
    if not np.isfinite(d) or d * SR < 1:
        raise ValueError("duration musí být kladná délka v sekundách.")
    m = plan.get("music", {})
    style = m.get("style", "ambient")
    if style not in ("dubstep", "ambient", "piano", "none"):
        raise ValueError("style může být dubstep, ambient, piano nebo none.")
    notes = m.get("notes")
    if notes is not None and (style != "piano" or m.get("drops") or m.get("breaks")):
        raise ValueError("Vlastní noty vyžadují style piano bez automatických zlomů.")
    bpm = m.get("bpm", 140 if style == "dubstep" else 72)
    intensity = m.get("intensity", 0.85)
    if not (30 <= bpm <= 260 and 0 <= intensity <= 1):
        raise ValueError("bpm musí být mezi 30 a 260, intensity mezi 0 a 1.")
    rng = np.random.default_rng(m.get("seed", 42))
    mix = np.zeros((round(d * SR), 2), "f4")
    if style != "none":
        events = marks(m, d) if notes is None else [(0, "intro"), (d, "end")]
        for (start, state), (end, after) in itertools.pairwise(events):
            a, b = round(start * SR), round(end * SR)
            if b <= a:
                continue
            section = Section(
                b - a,
                rng,
                root(m.get("key", "D")),
                60 / bpm,
                intensity,
                style == "piano",
            )
            mix[a:b] = section.arrange(style == "dubstep", state, after, notes)
            del section
        mix = filtered(mix, 26, "high")
        # Kompresor se společnou obálkou chrání stereo i krátké nástupy.
        power = ndimage.uniform_filter1d(np.mean(mix**2, axis=1), round(0.05 * SR))
        gain = np.minimum(1, (0.115 / np.maximum(power, 1e-8)) ** 0.27)
        gain = ndimage.minimum_filter1d(gain, round(0.022 * SR))
        mix *= ndimage.uniform_filter1d(gain, round(0.024 * SR))[:, None]
    details(mix, plan, rng)
    master = 0.59 * np.tanh(1.19 * mix)
    fade = min(round(0.01 * SR), len(master) // 2)
    if fade:
        master[:fade] *= ease(np.linspace(0, 1, fade))[:, None]
        master[-fade:] *= ease(np.linspace(1, 0, fade))[:, None]
    wavfile.write(str(wav_path), SR, np.rint(master * 32767).astype("<i2"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("wav", type=Path)
    args = parser.parse_args()
    render(json.loads(args.plan.read_text(encoding="utf-8")), args.wav)
