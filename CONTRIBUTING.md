# Údržba skillu

Zdrojové soubory upravuj ve složce [geolokace](skills/geolokace-fotografii-cr/) nebo [filmu](skills/geolokacni-film/). Ze stejných souborů čerpá [marketplace pro Claude Code a Codex](.claude-plugin/marketplace.json) i [skript pro sestavení ZIPů](balicek.py). Nové soubory určené k instalaci přidej do odpovídajícího seznamu `SOUBORY` nebo `FILM_SOUBORY`.

Z kořene repozitáře spusť testy a sestav oba archivy.

```sh
(cd skills/geolokace-fotografii-cr && python -m unittest discover -s ../../tests)
python balicek.py
```

Testy používají [závislosti skillu](skills/geolokace-fotografii-cr/requirements.txt). Bez volitelné knihovny `rasterio` přeskočí testy převodu výškových dlaždic.
Pro úplné testy filmu přidej [závislosti filmu](skills/geolokacni-film/requirements.txt) a zpřístupni příkazy `ffmpeg` a `ffprobe`.

Galerie zahrnuje i výsledky výpočtů připravených pro konkrétní fotografie. Pracovní skripty a rozsáhlá zdrojová data k těmto případům nejsou součástí pluginu ani ZIPu.
