# Údržba skillu

Zdrojové soubory upravuj ve složce [skills/geolokace-fotografii-cr](skills/geolokace-fotografii-cr/). Ze stejných souborů čerpá [marketplace pro Claude Code a Codex](.claude-plugin/marketplace.json) i [skript pro sestavení ZIPu](balicek.py). Nové soubory určené k instalaci přidej také do seznamu `SOUBORY` v tomto skriptu.

Z kořene repozitáře spusť testy a sestav aktuální ZIP.

```sh
(cd skills/geolokace-fotografii-cr && python -m unittest discover -s ../../tests)
python balicek.py
```

Testy používají [závislosti skillu](skills/geolokace-fotografii-cr/requirements.txt). Bez volitelné knihovny `rasterio` přeskočí testy převodu výškových dlaždic.

Galerie zahrnuje i výsledky výpočtů připravených pro konkrétní fotografie. Pracovní skripty a rozsáhlá zdrojová data k těmto případům nejsou součástí pluginu ani ZIPu.
