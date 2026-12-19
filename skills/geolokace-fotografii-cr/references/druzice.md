# Družicové snímky pro výběr oblasti a odhad období

[Skript druzice.py](../scripts/druzice.py) umí najít vhodný záběr, uložit jeho výřez, spočítat vegetační index a vyhledat místa, kde se na více snímcích opakuje červená barva pole. Záběry porovnávej v totožných hranicích, ve stejné mřížce a s doloženým datem měření.

## 1. Vyhledej položky a stáhni výřez

[Microsoft Planetary Computer STAC](https://planetarycomputer.microsoft.com/api/stac/v1/search) poskytuje metadata [Sentinel-2 L2A](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-2-l2a) a [Landsat Collection 2 Level-2](https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2). Pro vlastní území uprav hranice WGS 84 v pořadí západ, jih, východ, sever a rozsah dnů v UTC.

```sh
python scripts/druzice.py hledej --druzice sentinel --bbox 14.11 49.81 14.18 49.86 \
  --od 2024-05-01 --do 2024-05-10 -o polozky.csv
```

Vyber ze sloupce `item` položku pokrývající zájmové území. Hodnota `oblacnost_pct` platí pro celou scénu. V jednom malém výřezu může být počasí jiné. Dotaz vypisuje nejvýše 200 položek, při upozornění zkrať období. Pro Landsat použij `--druzice landsat`.

```sh
python scripts/druzice.py stahni ID_ZE_SLOUPCE_ITEM --bbox 14.11 49.81 14.18 49.86 \
  --rozmer 500 550 -o zaber
```

Každou položku ulož do vlastní složky. [Rozhraní výřezů](https://planetarycomputer.microsoft.com/api/data/v1/) dostává cestu `item/bbox/{z},{j},{v},{s}/{šířka}x{výška}`, parametry `collection`, `item` a jednou či vícekrát `assets`. Výchozí rozměr je 180 × 180 pixelů.

| Soubor | Sentinel-2 | Landsat |
|---|---|---|
| `pasma.tif` | `B04`, `B08` | `red`, `nir08` |
| `maska.tif` | `SCL` | `qa_pixel` |
| `barvy.png` | `visual` | `red`, `green`, `blue` s rozsahem 7273 až 18600 |
| `zdroj.json` | ID, rozsah, rozměry, přesné URL a otisky SHA-256 | stejné údaje |

Barevný náhled a pásma se interpolují bilineárně. Třídy kvality vyžadují nejbližšího souseda. Větší výstupní rastr sám o sobě nezlepší rozlišení senzoru.

## 2. Změř vegetaci ve stejném výřezu

Pro čtení GeoTIFF doinstaluj `python -m pip install rasterio`. Pokud už máš dvourozměrná pole `red`, `nir` a celočíselné `qa` společně v jednom NPZ, použij místo obou TIFF jedinou cestu k NPZ. V tom případě rasterio nepotřebuješ.

```sh
python scripts/druzice.py ndvi zaber/pasma.tif zaber/maska.tif --druzice landsat -o vegetace.npz
```

U Sentinel-2 vyžaduje příkaz také `--posun`. Ověř v metadatech konkrétních pásem, zda vrácené digitální hodnoty vyžadují přičtení posunu. Například u dřívějších dat s nulovým posunem použij následující příkaz.

```sh
python scripts/druzice.py ndvi zaber/pasma.tif zaber/maska.tif --druzice sentinel --posun 0 -o vegetace.npz
```

- **Sentinel-2** používá pro obě pásma přepočet `(DN + posun) × 0,0001`. Parametr se zadává v digitálních jednotkách. Pro záběry se shodným posunem obou pásem odpovídajícím odrazivosti −0,1 zadej `--posun -1000`. Zahrnují se pouze třídy SCL 4 a 5, vegetace a nezarostlá půda.
- **Landsat** používá `DN × 0,0000275 − 0,2` a filtr `(qa_pixel & 63) == 0`. Vylučuje výplň, okolí oblačnosti, příznak cirrů, oblačnost, stín a sníh. Příznak vody leží mimo tuto masku. Před porovnáním proto vyber pouze suchou zem.
- **NDVI** je `(NIR − R) / (NIR + R)`. Soubor obsahuje pole `ndvi` a logickou masku `platne`. Nepoužitelné pixely včetně nulových vstupních hodnot, záporných odrazivostí a součtu nejvýše 0,001 mají hodnotu NaN.

Porovnávej mediány z týchž ploch uvnitř polí, mimo jejich smíšené okraje. U každé plochy uváděj podíl platných buněk. Vysoký NDVI svědčí o zelené vegetaci. Neurčuje výšku trávy, druh plodiny ani přesný den fotografie.

## 3. Hledej opakovaný odstín ornice

Použij konzistentní osmibitové náhledy v barvách Sentinel-2 `visual`. Nekombinuj je s jinak barevně vyváženými daty Landsat. Snímky předem zarovnej na stejnou mřížku. Skript kontroluje rozměry, nedokáže z obyčejného PNG určit jeho zeměpisnou polohu. Odstraň oblaka a stíny například nulovou hodnotou alfa. Připrav CSV se záhlavím `datum,soubor`, dnem `RRRR-MM-DD` a cestou k obrázku vzhledem k CSV.

```sh
python scripts/druzice.py puda snimky.csv -o puda.npz
python scripts/druzice.py puda snimky.csv --regionalni -o oblast.npz
```

1. Vstup projde barevným filtrem při `82 < R < 237`, `B > 20`, `B < G + 4`, `R > G + 9`. Skóre `(R − G − 0,70 × |G − B|) × 180 / (130 + 0,3 × R)` se omezí na 0 až 70. Ostatní dostanou nulu. Použitelné pozorování vyžaduje také `15 < G < 235` a nenulovou hodnotu alfa.
2. V každém pixelu se za jeden den ponechá maximum. Běžný režim vezme druhé nejvyšší denní maximum. Překryv dvou dlaždic ze stejného dne se tak nepočítá dvakrát.
3. Regionální režim nejprve vyhladí barvy oknem 2 × 2 pixely. Potom průměruje druhou a třetí denní hodnotu. Maximum zelenání `g` ze všech snímků je menší z hodnot `G − R` a `2 × (G − B)`, omezená na 0 až 50 a následně maximalizovaná v čase. Výsledná váha je `0,75 + 0,25 × min(g / 10, 1)`.
4. V NPZ čti `skore` spolu s počtem platných dnů `dny`. Při nedostatku měření zůstává NaN. Další pole jsou `druha`, `treti` a `zelena`. Ulož si také souřadnice mřížky, NPZ je samo nezapisuje.

### Volitelné krajinné filtry

Pro metrickou mřížku v S-JTSK lze přidat `--podklady podklady.npz` s libovolnou kombinací následujících zarovnaných polí a `--souhrn`. Krok musí odpovídat režimu. Při použití prostých výřezů WGS 84 nemají okna garantované rozměry v metrech.

- V běžném režimu s krokem 120 m se potlačí okolí adresních bodů `adresy` v okně 3 × 3. ESA `worldcover` ponechá pole třídy 40. V okně 25 × 25 se uplatní váhy `min(podíl stromů / 0,15, 1)` a `min(podíl trávy / 0,13, 1)` ze tříd 10 a 30. Pro směrodatnou odchylku výšek DMR `z` v metrech se váha lineárně interpoluje mezi body (0, 0), (7, 0,3), (16, 1), (50, 1), (100, 0,3). Souhrn průměruje pět nejvyšších skóre v bloku 10 × 10 a vyhlazuje se Gaussovým filtrem se směrodatnou odchylkou 2,1 bloku.
- V regionálním režimu s krokem 40 m se použijí jen adresní body v okně 5 × 5. Souhrn průměruje 26 nejvyšších hodnot v bloku 25 × 25. Vyhlazení odpovídá 1,4 bloku.
- Výstupní pole `souhrn` a `vyhlazene` nezahrnují neúplné bloky na východě a jihu. Chybějící hodnoty do souhrnu vstupují nulou. Výsledek proto vždy čti spolu s pokrytím. Jde o předvýběr oblastí pro následnou kontrolu terénu. Sám o sobě neudává pravděpodobnost místa pořízení.
