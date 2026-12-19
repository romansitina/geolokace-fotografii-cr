# Předvýběr stanovišť podle mapových objektů

Použij [filtry.py](../scripts/filtry.py), když na nové fotce poznáš vztah dvou či více objektů. Nejprve určuj pouze jejich **vzájemnou polohu**. Odpovídá-li několik míst, ulož je pro další kontrolu. Až výškopis ukáže, co odtud může být skutečně vidět.

## Příprava dat

1. Vyber výřez a stáhni jednotlivé vrstvy přes [zdroje.py](../scripts/zdroje.py). Čísla a názvy ověř v [katalogu zdrojů](zdroje.md). Do okolí přidej rezervu alespoň o velikosti dosahu. U hranice výřezu by jinak chyběly cílové objekty.
2. Vlož každou vrstvu jako GeoJSON `FeatureCollection` ve WGS 84, souřadnice v pořadí **délka, šířka**. Za jednu volbu můžeš napsat více souborů oddělených mezerami. Skript převede geometrie do EPSG:5514, rozdělí vícedílné objekty a odstraní shodné geometrie. Vzdálenosti níže jsou v metrech.
3. Pro první průchod zvol větší krok a široké tolerance. Zužuj jen podmínky, které lze ze snímku dobře změřit. Každý režim vypíše dostupné volby přes `--help`. Příkazy níže používají zástupná jména pro tvé vlastní vstupy. Každý zapisuje do stejného souboru `body.csv`, proto při porovnávání variant změň jméno výstupu.

### Voda, vedení a případně stožáry

```sh
python scripts/filtry.py voda --voda voda.geojson --vedeni vedeni.geojson \
  --stozary stozary.geojson --dosah 1800 --zpet 60 --uhel 60 -o body.csv
```

- Použij polygony ZABAGED® 132, linie 88 a volitelně body 87. Každý stožár se přiřadí k nejbližšímu vedení do vzdálenosti `--odstup`. Bez stožárů se vzorkují osy vedení po úsecích nejvýše `--krok`.
- Podél místní tečny vedení zkus oba směry. Stanoviště vznikne ústupem `--zpet` od vzorku. Body ve vodě se vyřadí. Dosah se měří k nejbližšímu břehu, ale azimut míří na vnitřní bod vodní plochy. U protáhlé nádrže ověř také směr k hrázi a k postranním zátokám.
- Cena je součtem úhlové odchylky osy pohledu od vedení dělené 90° a vzdálenosti k břehu dělené dosahem. Výchozí minimum plochy je nula. Vyšší `--plocha` v m² může vyřadit i správné místo.

### Skála, cesta a zástavba

```sh
python scripts/filtry.py skala --skaly utvary.geojson balvany.geojson \
  --cesty pesiny.geojson cesty.geojson --domy stavby.geojson \
  --krok 10 --odstup 20 --pocet 3 --dosah 180 -o body.csv
```

- Skály mohou být body, linie či polygony (ZABAGED® 10 a 130). Pěšiny 82, cesty 83 a turistické trasy 150 vstupují jako linie. Použij jednu sadu půdorysů nebo definičních bodů budov. U adresních míst RÚIAN 1 odpovídá počet adresám a může nadhodnotit počet staveb.
- Podél cesty se ponechají vzorky vzdálené od skály nejvýše `--odstup`. V obou směrech tečny se počítají budovy ve výseči ±`--uhel` a ve vzdálenosti od `--minimum` do `--dosah`. Cena je součtem vzdálenosti ke skále dělené přípustným odstupem, nejmenší úhlové odchylky domu dělené 90° a převrácené hodnoty počtu domů ve výseči.
- Ověř v DMR převýšení a stranu prudšího svahu. V DMP zkontroluj zákryty střech. Umístění budov používej pouze při porovnávání krajiny.

### Louka, strom a volitelná hrana pole

```sh
python scripts/filtry.py louka --louky trava.geojson --stromy stromy.geojson \
  --pole pole.geojson --minimum 100 --dosah 800 --krok 30 -o body.csv
```

- Použij travní polygony ZABAGED® 139 a stromy či lesíky 14. U vrstvy 138 vyber přes `zdroje.py objekty` pouze `--filtr "typ_pudy_p = 'orná půda'"`.
- Body pravidelné sítě uvnitř luk se spojí se stromy v přípustné vzdálenosti. Přidáš-li pole, jeho hranice musí být u stromu do `--odstup`. Cena je součtem odchylky vzdálenosti stromu od středu zadaného intervalu dělené dosahem a případné vzdálenosti od hrany pole dělené přípustným odstupem. Pokud vzdálenost neznáš, zkus více rozsahů.
- Stav porostu ověř v ortofotu z odpovídajícího období. Chybějící strom v současné mapě nemůže sám lokalitu vyloučit.

### Silnice a značka

```sh
python scripts/filtry.py silnice --silnice osy.geojson --znacky stanoviste.geojson \
  --strana prava --minimum 20 --dosah 100 -o body.csv
```

- Použij linie ZABAGED® 79 nebo 80 a body stanovišť známého druhu značky. Ke stažení stanovišť se zadanou kombinací značek použij `zdroje.py objekty rsd 0` s volbou `--obsahuje` a požadovanými kódy. Výstupní GeoJSON předej přímo přes `--znacky`.
- U samostatných exportů z ŘSD nástroj přijímá i prostorový výstup ArcGIS JSON z vrstvy 0 s `outSR=4326`. Volitelná `--tabulky` očekává data z tabulky 2 **předem omezená na hledanou dodatkovou značku**. Zachovají se body s `ID_STAN` obsaženým ve vybraných `ID_ZNACENI`. Bez tabulky se použijí všechny dodané body.
- Značka se promítne na osu silnice do `--odstup`. Podle strany ve směru jízdy se zkouší jeden nebo oba příjezdy. Minimum a dosah udávají délku po ose. Cena je součtem příčné vzdálenosti značky od osy dělené přípustným odstupem a úhlové odchylky dělené 90°.
- Výpočet nepokračuje přes konce jednotlivých linií. Předem spoj navazující úseky stejné vozovky. Zkontroluj směr provozu, křivost, čáry, skutečnou orientaci značky a datum evidence.

## Jak číst a ověřit výsledek

- `--posun` znamená úhlovou polohu cíle vůči středu snímku. Doprava je kladná. Při šířce snímku `w`, souřadnici cíle `u` a vodorovném zorném poli `F` použij pro běžnou perspektivu přibližně `atan((2*u/w - 1) * tan(F/2))`. Vstup i výstup goniometrických funkcí převeď podle potřeby mezi radiány a stupni.
- `--okno XMIN YMIN XMAX YMAX` omezuje jen stanoviště na obdélník v S-JTSK / Krovak East North. Hodnoty můžeš převzít z `bbox_5514` v protokolu zdrojů. GeoJSON může obsahovat i pokračování objektů daleko mimo zadaný výřez.
- Výstupní CSV obsahuje `x,y` v EPSG:5514, `azimut` po směru hodinových ručiček od **severu mapové sítě**, `cena` pro řazení v témže běhu a `vzdalenost_m` vzdušnou čarou k cílovému bodu. Nižší cena značí přednost při ověřování. Nemá význam pravděpodobnosti ani chyby v metrech.
- Z blízkých návrhů do `--rozestup` s rozdílem azimutu pod 25° zůstává ten s nejnižší cenou. Počet řádků omezuje `--limit`. Prázdné CSV se záhlavím signalizuje nulový výběr. Ověř pokrytí a uvolni nejslabší podmínku.
- Pro viditelný obzor použij `body.csv` jako vstup do [obzor.py](../scripts/obzor.py) v režimu `hledej` s `--smer-z-csv --smery -25 26 3`. Bez obzoru porovnej nezávislé body přes [kamera.py](../scripts/kamera.py). Vedle výsledku uveď i neověřené předpoklady.
