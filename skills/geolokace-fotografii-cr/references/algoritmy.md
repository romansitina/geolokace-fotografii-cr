# Od snímku k poloze kamery

Příkazy níže jsou ukázkou použití na vlastních datech. Parametry přizpůsob rozlišení, terénu a typu fotografie. Proměnná `P` označuje pracovní složku. Uživatelův originál zachovej.

## 1. Měření

```sh
P=prace
mkdir -p "$P"
python scripts/snimek.py vstup.jpg -o "$P/foto.jpg"
python scripts/obzor.py zmer "$P/foto.jpg" --pas 80 350 --sloupce 30 970 --prah 110 -o "$P/obzor.csv"
```

Skript nejprve otočí obraz podle EXIF. Volitelný `--vyrez L T R B` vynechá pruhy a systémové ovládání. Pravá a dolní mez leží vně výřezu. Matematický model předpokládá střed projekce uprostřed výsledku. U asymetrického ořezu či panoramatu zkontroluj projekci. Široké panorama rozděl na překrývající se výřezy nebo pracuj s úhlovou osou původního panoramatu.

V každém vybraném sloupci vezme `zmer` první pixel, který má modrou složku pod prahem. Hodí se pro tmavý hřbet proti světlé obloze. Prah zvol podle vzorků oblohy a svahu a porovnej aspoň dvě hodnoty. Zkontroluj, zda měření neleží na hranici pásu. Mraky, větve a stožáry mohou výsledek zcela změnit. Oprav CSV ručně nebo ho vytvoř přímo s hlavičkou `x,y`. Použij středy pixelů od 0, vlevo nahoře. Zakryté úseky vynech, nepřemosťuj je umělými hodnotami. Pro nezávislou zkoušku vynech z ladění například jeden zřetelný vrchol.

## 2. Předvýběr podle mapy

Nejprve stanov území a velikost kroku. Pracuj po dlaždicích s přesahem větším než nejdelší paprsek. V rovině může obzor tvořit blízký pás stromů. U hor musí model pokračovat desítky kilometrů, případně za hranici ČR. Pro širší hledání zvol řidší rastr nebo Copernicus GLO-90 a pro okolí kandidátů GLO-30 nebo ČÚZK. Před spojením převeď rastry do společné horizontální i výškové soustavy. Výšky z globálního modelu mohou zahrnovat porosty.

Získej [objekty z map](zdroje.md) a použij [předvýběr podle jejich vztahů](filtry.md). Stanoviště lze dodat i ručně jako CSV `x,y` v metrech EPSG 5514, případně doplnit `azimut`. Mřížku pokládej na možné místo pozorovatele. Pokud máš pouze známý cíl v dálce, zvaž body na oblouku kolem něj.

Při plošném průzkumu členité zemědělské krajiny lze použít následující původní postup. Jde o výběrové váhy, které je třeba přizpůsobit záběru.

1. Na rastru po 120 m spočti četnost červené ornice podle [družicových dat](druzice.md). Vezmi druhé nejvyšší denní skóre. Podrobnější průchod použije 40 m a průměr druhého a třetího maxima.
2. Podle ESA WorldCover v200 nech ornou půdu, vyluč buňky kolem adres RÚIAN v okně 3 × 3, v detailu 5 × 5. V okolí 3 × 3 km snižuj váhu úměrně nedostatku stromů pod 15 % a travních porostů pod 13 %.
3. Směrodatné odchylce výšek v tomtéž okolí přiřaď po částech lineární váhy v bodech (0 m, 0), (7 m, 0,3), (16 m, 1), (50 m, 1) a (100 m, 0,3). Jde o popis zvlněné krajiny z jednoho typu záběru.
4. V buňce 1,2 × 1,2 km seřaď 100 hodnot a zprůměruj pět nejvyšších. Po Gaussově vyhlazení se směrodatnou odchylkou 2,52 km vyber několik oddělených maxim. Vyzkoušej i odlišně zbarvené oblasti. Jemný průchod po travních porostech používal mřížku 30 m a další průchody vycházely ze stromů a hran polí.

## 3. Porovnání panoramat

```sh
python scripts/obzor.py hledej "$P/teren.npz" "$P/body.csv" "$P/obzor.csv" \
  --rozmer 1000 600 --dosah 20 1800 --oko 1.6 --smery 0 360 3 \
  --uhly 42 52 62 72 82 --odstup 50 --pocet 5 -o "$P/vyber"
```

Nástroj prohledá stanoviště v dodaném CSV. Pro relativní směry přidej `--smer-z-csv --smery -25 26 3`. Úhly se měří po směru hodinových ručiček od severu souřadnicové sítě. Pro každý směr hledá maximum výrazu

```text
tan(elevace) = (výška povrchu − výška oka) / vzdálenost − vzdálenost / (2 × 7 400 000 m)
```

Efektivní poloměr Země zahrnuje přibližnou refrakci. DMP se pro zvýraznění vyšších překážek uplatní při rozdílu vůči DMR od 1,6 do necelých 80 m. Nejde o spolehlivou klasifikaci vegetace. Paprsek s méně než 95 % platných vzorků se v hledání nepoužije. Pokud chybí kus nutného obzoru, zvětši výřez. Náročnost roste s počtem stanovišť, směrů a vzorků po paprsku. Pythonový průchod je určen pro zúžený výběr. Původní rozsáhlé průchody používaly také optimalizované smyčky v C++.

Pro šířku `W` a vodorovný úhel `F` je ohnisko v pixelech `f = W / (2 tan(F/2))`. Směr sloupce se od osy odchyluje o `atan((x + 0,5 − W/2)/f)`. Hrubý průchod používá až 73 bodů, proloží posun a lineární náklon. K průměrné absolutní chybě přidá 0,28násobek průměrné absolutní změny reziduí a penalizaci nadměrného náklonu. Tím rozlišuje i tvar podobně vysokých kopců. Při horském průzkumu lze nejprve hledat s úhlovým krokem 0,25° a výškami v rozestupu 90 m a dále zpřesňovat kolem vrcholů.

Druhý průchod bere nejlepší stanoviště, přepočítá panorama po 0,1° a inverzní projekcí dolaďuje azimut, zorné pole, sklon a náklon robustní metodou nejmenších čtverců `soft_l1`. Počáteční rozsahy směru a zorného pole jsou startovní návrhy. Výsledek se může při ladění posunout. `poradi.csv` řadí kandidáty podle přibližné odchylky přepočtené na pixely. Vedle jsou soubory `kamera-1.json` atd. Vzdálenost `--odstup` omezuje shlukování výsledků. Pro jemnější hledání vytvoř hustší sadu bodů kolem několika kandidátů a zopakuj výpočet.

## 4. Kamera, měřítko a nezávislá kontrola

Do `kotvy.csv` napiš hlavičku `x,y,z,u,v,role`. První dvě hodnoty jsou záporné souřadnice S-JTSK / Krovak East North v pořadí východ, sever. Třetí je absolutní výška Bpv v metrech, například terén plus výška stožáru. Dvojice `u,v` je poloha na snímku v pixelech. Pro samotné promítnutí ji nech prázdnou. Roli `ladit` nastav jen u kalibračních bodů, jinak použij `kontrola`.

```sh
python scripts/kamera.py "$P/teren.npz" "$P/foto.jpg" "$P/vyber/kamera-1.json" \
  "$P/kotvy.csv" --dolad -o "$P/kontrola"
```

Bez `--dolad` nástroj pouze promítá. Pro ladění vyžaduje aspoň čtyři prostorově rozložené body. Zvol body v různých vzdálenostech i výškách. Šest parametrů včetně polohy se může přizpůsobit i chybně spárovaným bodům. Poloha se mění nejvýše o 60 m v každé ose, výška oka nad terénem se nemění. Oranžový kruh v `body.png` označuje měření, tyrkysový křížek projekci. `body.csv` udává eukleidovskou vzdálenost. Bod v záběru ještě může ležet za kopcem. Zkontroluj výškový profil.

- **Silnice.** Z ortofota odečti protější okraje asfaltu v příčných řezech, střednici vyhlaď kubickým splinem a parametrizuj podle délky oblouku. Vyznač vnitřní kraje pruhů a středy přerušovaných čar. Vezmi výšku vozovky z modelu a zkus i příčný sklon. Podle bližších bodů nastav kameru, na vzdálenějších čarách vyhodnoť chybu. Značka v registru může ležet mimo skutečný sloupek. Kontroluj směr a číslo nosiče.
- **Voda a vedení.** Ověř typ stožáru, pořadí podpěr a jejich směr, odhad výšky hladiny a tvar vzdálené hráze. Pro historickou hladinu omez rovinu výšky vody polygonem ze stejného období. Zakreslený vodič je schéma, pokud neznáš průvěs. Samostatnou kontrolou může být obrys údolí. Chybějící malá plocha v dnešním filtru nevyvrací starý záběr.
- **Skála bez obzoru.** Využij lokální sklon, orientaci spádnice, vztah stezky k zástavbě a střechy v protizáběru. Letecký výškopis zachycuje jedinou výšku na polohu. Převisy, hrany mezi vzorky a povrch pod hustými korunami proto nelze spolehlivě ověřit na centimetry.

## 5. Render a zhodnocení

```sh
python scripts/teren.py "$P/teren.npz" "$P/foto.jpg" "$P/vyber/kamera-1.json" -o "$P"
python scripts/obzor.py porovnej "$P/obzor.csv" "$P/profil.csv"
```

Při zpřesnění v kroku 4 nahraď kameru souborem `kontrola/kamera.json`. Pro ručně určenou kameru stačí tento formát s vlastními hodnotami.

```json
{"x": -700000, "y": -1050000, "azimut": 180, "fov": 62, "sklon": -4,
 "naklon": 0, "oko": 1.6, "dosah": 1800, "blizky": [250, 700], "vrstevnice": 5}
```

Úhly jsou ve stupních, kladný sklon míří nahoru, kladný náklon otáčí obraz po směru hodinových ručiček. Dosah vyjadřuje hloubku ve směru pohledu. Vodorovná vzdálenost na okraji může být delší. `poloha.json` převádí směr na zeměpisný azimut přes dvě blízké polohy a obsahuje odkaz na Mapy.cz. Před vykreslením ověř, zda model pokrývá celý potřebný výhled. Render skončí na okraji dostupných dat. Větší rastry zpracovávej po výřezech.

- `render.png` zobrazuje první průsečíky paprsků s povrchem. Barvy a světlo jsou ilustrativní. `linky.png` obsahuje průhlednou vrstvu čar, `prekryv.png` jejich složení se snímkem. Tyrkysová sleduje obzor povrchu. Oranžová je nejvyšší úhel holé země ve vzdálenostním pásu `blizky`. Pokud maximum leží na hranici pásu, nemusí jít o skutečný hřbet. Bílé čáry spojují přechody výškových hladin na viditelném terénu. Hodnota `vrstevnice` je interval v metrech, nula je vypne.
- U `porovnej` uváděj počet společných sloupců, průměr absolutních svislých odchylek, medián a 90. percentil. Odchylka na celé projekci se může lišit od řadicího skóre, třeba kvůli bližším stromům nebo odlišnému vzorkování. Sousední sloupce nejsou nezávislé pokusy.
- Posuň stanoviště, změň výšku oka, model povrchu i rok ortofota. Uveď, zda alternativa stále sedí. Nejistotu odvoď z rozptylu věrohodných poloh a chyb podkladů, nikoli z počtu desetinných míst. Pro graf, posuvník a PDF pokračuj podle [výstupů](vystupy.md).

## 6. Přeshraniční hřebeny z Copernicus DEM

Pro vzdálený obzor použij [copernicus.py](../scripts/copernicus.py). Pracuje se soubory GeoTIFF z veřejných úložišť [GLO-90](https://copernicus-dem-90m.s3.amazonaws.com/) a [GLO-30](https://copernicus-dem-30m.s3.amazonaws.com/). Zkontroluj [popis produktu a podmínky užití](https://registry.opendata.aws/copernicus-dem/). Zdroj zachycuje povrch včetně části budov a vegetace.

1. Nastav proměnné `LAT` a `LON` podle středu své oblasti ve WGS 84. Volba `--adresy` vypíše pouze adresy potřebných dlaždic pro obálku výřezu včetně malé rezervy. Ke zjištění adres nepotřebuješ síť ani knihovnu Rasterio.
2. Ulož vybrané soubory z uvedených adres do složky `$P/dlazdice`. Zachovej názvy původních TIFF. Nezbytné jsou jen soubory z vypočteného seznamu. Pokud máš vlastní úložiště, funguje také jedna podsložka na dlaždici se stejným názvem bez přípony.
3. Pro převod nainstaluj volitelnou knihovnu `python -m pip install rasterio`. Volby středu, šířky a produktu nech shodné. Skript sám nic nestahuje.

```sh
python scripts/copernicus.py --stred "$LAT" "$LON" --sirka 90000 --rozliseni 90 \
  --adresy > "$P/adresy.txt"
python scripts/copernicus.py --stred "$LAT" "$LON" --sirka 90000 --rozliseni 90 \
  --slozka "$P/dlazdice" -o "$P/hory.npz"
```

Výstupní čtverec má krok v metrech podle produktu. Volitelný `--krok` jej mění a `--sirka` se zaokrouhlí nahoru na celé buňky. Jemnější převzorkování nezpřesní původní měření. Skript převede středy výstupních buněk do souřadnic zdroje, využije skutečný rozměr každé dlaždice a při bilineární interpolaci na rozhraní sečte příspěvky sousedních dlaždic. Chybějící výšky bez platných sousedů zůstanou `NaN`. Soubor `hory.npz.zdroje.json` uvádí rozsah, názvy souborů, adresy produktů, kontrolní otisky a počet chybějících buněk.

Použij `hory.npz` místo lokálního výřezu při samostatném průchodu `obzor.py hledej`. Vzdálenostní pás `--dosah` nastav s ohledem na rozsah modelu i odstup od okrajů. Hledej jen z bodů mimo vysoký porost a budovy, jinak může model nadhodnotit výšku objektivu. **Převedené jsou jen vodorovné souřadnice do EPSG:5514.** Výšky `z` zůstávají vztažené k EGM2008. Před kombinací s výškami Bpv z ČÚZK je nutné výškový systém sjednotit. Vrstevnice odvozené z tohoto produktu sledují povrch včetně porostu.
