# Srovnání fotografie s modelem a zpráva v PDF

Skript [zprava.py](../scripts/zprava.py) vytvoří tři soubory z jednoho popisu. Běží bez internetu. K samotnému exportu stačí Python 3.11 nebo novější, Pillow a ReportLab. Při kopírování skriptu zachovej vedle něj i [rozhrani.py](../scripts/rozhrani.py) a adresář [assets](../assets/) se šablonou HTML a písmy.

| Soubor | Co obsahuje |
|---|---|
| `srovnani.jpg` | Fotografii a pohled z modelu vedle sebe, název lokality a původ podkladů. |
| `srovnani.html` | Dělicí čáru mezi fotografií a modelem. Pokud přidáš překryv, vpravo ho můžeš zaměnit za model. |
| `zprava.pdf` | Verzi pro tisk na A4, volitelně s překryvem, grafem shody obzorů, rozborem a odkazy na podklady. |

## Základní postup

1. Připrav fotografii a model ve stejné perspektivě, orientaci a rozlišení. Ořízni černé okraje před výpočtem kamery. Skript při čtení respektuje orientaci EXIF a odmítne různé rozměry. Stejná velikost sama nezaručuje stejný výřez.
2. Vlož do složky `pripad` fotografii `foto.jpg` a obraz z modelu `render.png`. Pokud už máš mřížku a parametry kamery, model, čáry i profil vytvoří [teren.py](../scripts/teren.py).

   ```sh
   python scripts/teren.py pripad/teren.npz pripad/foto.jpg pripad/kamera.json -o pripad
   ```

3. Vytvoř formulář. Příkaz vytvoří také adresář, pokud chybí, a odmítne přepsat už existující soubor.

   ```sh
   python scripts/zprava.py --sablona pripad/zprava.json
   ```

4. Nahraď pomocné texty vlastními zjištěními. Pro rychlý export můžeš formulář zkrátit na čtyři povinné položky.

   ```json
   {
     "nazev": "Výhled z louky",
     "foto": "foto.jpg",
     "render": "render.png",
     "zaver": "Shoduje se tvar sedla. Druhý hřbet zakrývá strom, takže přesná poloha zůstává otevřená."
   }
   ```

5. Sestav výstupy a otevři PDF i HTML ke kontrole.

   ```sh
   python scripts/zprava.py pripad/zprava.json --vystup vysledky
   ```

Cesty v JSON se vztahují ke složce tohoto souboru. Cesty z příkazové řádky se vztahují k pracovnímu adresáři. Bez volby `--vystup` se soubory vytvoří vedle JSON. Při opakování se stejnojmenné výstupy přepíší. Pro každý další úhel nebo lokalitu použij vlastní adresář.

## Volitelné položky

| Klíč | Hodnota | Účel |
|---|---|---|
| `prekryv` | `"prekryv.png"` nebo `"linky.png"` | Celý pohled s čarami, případně průhledná vrstva, kterou skript položí na fotografii. |
| `legenda` | text | Vysvětli barvy a krok vrstevnic. Označ čáry, které může ve skutečnosti zakrývat les nebo stavba. |
| `poznamka` | text | Přidej údaje o výšce kamery, náklonu, rozlišení modelu nebo stáří podkladů. |
| `autorstvi` | krátký text | Uveď původ fotografie a dat. Text se objeví ve všech třech výstupech. |
| `mapa` | odkaz HTTPS | Vlož například adresu z položky `mapa` souboru `poloha.json` od skriptu `teren.py`. |
| `parametry` | `[["Zorné pole", "62°"], ["Azimut", "221°"]]` | Stručné údaje pod titulkem. Rozlišuj zeměpisný azimut a směr od severu mapové sítě. |
| `rozbor` | `[["Co souhlasí", "Popis shody."], ["Co zbývá ověřit", "Popis omezení."]]` | Samostatné oddíly v PDF. Uveď i zamítnuté možnosti a míru nejistoty. |
| `zdroje` | seznam dvojic ve tvaru `[["Název podkladu", "https://example.org/"]]` | Klikací odkazy v PDF. Před sdílením dosaď konkrétní služby ze [seznamu zdrojů](zdroje.md) a odstraň přístupové klíče. |
| `profil` | objekt | Přidá stránku s grafem podle následujícího návodu. |

## Jak přidat do PDF měření shody

Použij profil fotografie z [obzor.py](../scripts/obzor.py) a `profil.csv` z [teren.py](../scripts/teren.py). Nejdřív vizuálně zkontroluj, zda měření nesleduje blízká stébla nebo vedení. U nečitelných míst vynech řádek nebo nech prázdné `y`.

```sh
python scripts/obzor.py porovnej pripad/obzor.csv pripad/profil.csv
python scripts/zprava.py pripad/zprava.json --graf pripad/obzor.csv pripad/profil.csv --vystup vysledky
```

Stejný výsledek získáš přidáním klíče `profil` do JSON. Pokud zadáš obě možnosti, přednost má `--graf`.

```json
{
  "profil": {"foto": "obzor.csv", "model": "profil.csv"}
}
```

- Oba soubory musí mít záhlaví `x,y`. Další sloupce jako `blizky_y` se ignorují. Hodnoty jsou v pixelech stejného snímku po shodném ořezu, od nuly zleva a shora.
- Skript páruje shodné hodnoty `x` a vyžaduje aspoň dvě společná měření. Duplicity odmítne. Chybějící sloupce nedopočítává.
- U každého modelu je průměr absolutních rozdílů `|y_foto - y_model|` v pixelech. Uveď rozsah sloupců a způsob výběru. Pokud stejná data pomohla při ladění kamery, číslo popisuje shodu po přizpůsobení. Nevyjadřuje pravděpodobnost ani polohovou chybu v metrech.

Při srovnání více modelů lze dodat společný soubor CSV. První řada je vždy fotografie a další jedna nebo dvě řady představují modely. Uveď sloupce `x` vzestupně, pouze s úplnými číselnými hodnotami. CSV používá čárku jako oddělovač a tečku v desetinných číslech.

```json
{
  "profil": {
    "csv": "porovnani.csv",
    "x": "x",
    "rady": [
      ["Fotografie", "y_foto"],
      ["Laserový model", "y_laser"],
      ["Novější povrch", "y_novy"]
    ]
  }
}
```

## Před předáním

- V HTML přetáhni dělicí čáru prstem nebo myší. Po zaměření klávesou Tab fungují šipky, Home a End. Soubor obsahuje obrázky i obslužný kód. Pokud náhled chatu skripty blokuje, stáhni HTML a otevři ho v prohlížeči.
- V PDF zkontroluj všechny stránky, česká znaménka, měřítko, popisky a odkazy. Do JPG a PDF se fotografie ukládá se ztrátovou kompresí. Pro měření používej původní soubor a číselné profily.
- Před sdílením zvaž práva k fotografii, obličeje, registrační značky a soukromé adresy. I v HTML je uložená celá fotografie včetně části schované pod modelem. Sdílej pouze výstupy, ke kterým máš svolení.
- Pro sazbu se používá [Source Sans 3](https://github.com/adobe-fonts/source-sans/tree/release/TTF) od Adobe v řezech Regular a Semibold. V balíčku je [původní licence SIL Open Font License 1.1](../assets/pisma/LICENSE.md).
