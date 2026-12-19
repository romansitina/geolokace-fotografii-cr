# Mapy a měření pro nové fotografie z Česka

## Výřez kolem kandidáta

Spouštěj příkazy z kořene dovednosti. Souřadnice v ukázce jsou jen příklad vstupu. Nahraď je středem vlastní oblasti. Tyto příkazy vyžadují síť. Posílají poskytovateli souřadnice, rozsah, případně čas nebo výraz filtru. Fotografie zůstává u tebe.

```sh
python scripts/zdroje.py teren --stred 49.95 15.26 --sirka 4000 --krok 2 --povrch dmp1g -o data/teren.npz
python scripts/zdroje.py ortofoto --stred 49.95 15.26 --sirka 600 --krok 0.5 -o data/dnes.png
python scripts/zdroje.py objekty zabaged 138 --stred 49.95 15.26 --sirka 4000 --filtr "typ_pudy_p = 'orná půda'" -o data/pole.geojson
python scripts/zdroje.py objekty ruian 7 --stred 49.95 15.26 --sirka 4000 -o data/katastry.geojson
```

- `--stred` očekává **šířku a délku** ve stupních WGS 84. Pro všechna volání lze místo něj zadat `--stred-jtsk X Y` v EPSG:5514. V této variantě S-JTSK jsou v Česku obě souřadnice záporné. První roste k východu, druhá k severu. Směr k severu mřížky se liší od zeměpisného severu.
- `--sirka` je délka strany čtverce v metrech. Pro rastr musí být násobkem `--krok` v metrech. Klient skládá dlaždice do 2 000 × 2 000 buněk, celkem nejvýše 8 000 × 8 000. Začni malými výřezy. U velkých ploch využij distribuci dat přes [Geoportál ČÚZK](https://geoportal.cuzk.gov.cz/) a znovu používej lokální kopie.
- Soubory `*.zdroje.json` obsahují přesné URL jednotlivých dotazů, čas stažení v UTC, SHA-256 odpovědí a u map také meze výřezu. Čas stažení se liší od data měření. Před sdílením zvaž citlivost souřadnic v protokolu.
- Pokud síť vrací chybu, ověř přístup ke konkrétní službě a dostupnost vrstvy. Přesměrování na PDF, prázdný obraz nebo chybějící údaje nejsou důkazem, že v daném místě hledaný objekt chybí. Pro práci bez připojení lze dodat NPZ, GeoJSON, PNG s PGW a CSV samostatně.

## Výšky a povrch

| Vrstva a poskytovatel | Co měří | Volba klienta |
|---|---|---|
| ČÚZK · [DMR 5G](https://ags.cuzk.gov.cz/arcgis2/rest/services/dmr5g/ImageServer) | Výška terénu po odstranění staveb a porostu, základ pro oko kamery a vrstevnice | `teren` vždy |
| ČÚZK · [DMP 1G](https://ags.cuzk.gov.cz/arcgis2/rest/services/dmp1g/ImageServer) | Starší povrch z leteckého laserového skenování, včetně korun a střech | `--povrch dmp1g` |
| ČÚZK · [DMP z obrazové korelace](https://ags.cuzk.gov.cz/arcgis2/rest/services/dmp/ImageServer) | Povrch odvozený z leteckých snímků, vhodný ke srovnání porostů | `--povrch dmp` |
| [Copernicus DEM GLO-90](https://copernicus-dem-90m.s3.amazonaws.com/) | Hrubý průchod pro velkou oblast a vzdálené hřebeny | [Převod dlaždic](algoritmy.md) přes `copernicus.py --rozliseni 90` |
| [Copernicus DEM GLO-30](https://copernicus-dem-30m.s3.amazonaws.com/) | Široký obzor včetně hřbetů za hranicemi, povrch s odlišným výškovým systémem | Samostatná dlaždice GeoTIFF, např. [N50 E015](https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N50_00_E015_00_DEM/Copernicus_DSM_COG_10_N50_00_E015_00_DEM.tif) |

Klient volá `ImageServer/exportImage` s `bboxSR=imageSR=5514`, `format=tiff`, `pixelType=F32` a bilineární interpolací. Získáváš interpolovaný rastr výšek v metrech Bpv. Nevypovídá o převisu skály nebo dutině. Zmenšení kroku nepřidá detaily původnímu měření. Neplatné buňky mají hodnotu `NaN`. Při práci s Copernicus DEM ověř [systém výšek a podmínky distribuce](https://registry.opendata.aws/copernicus-dem/), převeď souřadnice a sjednoť výškový základ před spojením s ČÚZK.

V souboru NPZ je `z` dvourozměrné pole výšek DMR a volitelný `povrch` jsou absolutní výšky DMP na téže mřížce. `x0, y0` určují vnější severozápadní roh, `krok` délku strany buňky. Střed buňky v řádku `j` a sloupci `i` od nuly je `x0 + (i + 0.5) * krok`, `y0 - (j + 0.5) * krok`. Výšku koruny nad terénem odhaduj z rozdílu DMP a DMR. Ověř stáří obou vrstev a možné chyby na okrajích porostu.

## Objekty a filtry

Čísla se vztahují k příslušné službě. Při novém běhu porovnej název vypsaný klientem s katalogem. Dotaz používá `MapServer/{id}/query`, `f=geojson`, `inSR=5514` a `outSR=4326`. GeoJSON zapisuje pořadí **délka, šířka**. Vrací se celé objekty protínající výřez. Program řadí podle identifikátoru, stránkuje přes `resultOffset` a kontroluje `exceededTransferLimit` i duplicity. Výchozí velikost stránky je 1 000, limit 50 000 prvků. Volby `--stranka` a `--limit` umožňují změnu.

| Služba | Čísla vrstev a využití |
|---|---|
| [ZABAGED® – polohopis](https://ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer) · `zabaged` | Skály a terénní tvary 10, 12, 13, 95, 130. Pěšiny 82, cesty 83, ulice 84 a turistické trasy 150. Budovy 99 a věžovité stavby 100. |
| [ZABAGED® – voda a vedení](https://ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer/132) | Přehradní hráze a jezy 22, vodní toky 93, břehové čáry 112 a vodní plochy 132. Stožáry elektrického vedení 87 a vedení 88. Nespoléhej jen na velké vodní plochy. |
| [ZABAGED® – půda](https://ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer/138) | Významné či osamělé stromy a lesíky 14, liniová vegetace 15, orná půda a další plochy 138, trvalé travní porosty 139, lesní půda se stromy 142. U vrstvy 138 hledej `typ_pudy_p = 'orná půda'`. |
| [RÚIAN](https://ags.cuzk.gov.cz/arcgis/rest/services/RUIAN/MapServer) · `ruian` | Adresní místa 1, základní sídelní jednotky 6, katastrální území 7 a obce 12. Pro vzdálenost zástavby využij i skutečné půdorysy, adresní místo může ležet mimo budovu. |
| [Metadata ČÚZK](https://ags.cuzk.gov.cz/arcgis/rest/services/Metadata/MapServer) · `metadata` | Ortofoto 12, archivní ortofoto 13, DMP z obrazové korelace 19, DMR 20, DMP 21. Některé výsledky mají `geometry: null`. Atributy listu jsou přesto dostupné. |

### Silnice a dopravní značení

```sh
python scripts/zdroje.py objekty rsd 0 --stred 49.617 13.807 --sirka 600 --obsahuje A22 E6 -o data/znacky.geojson
python scripts/zdroje.py objekty uls 24 --stred 49.617 13.807 --sirka 600 -o data/silnice.geojson
python scripts/filtry.py silnice --silnice data/silnice.geojson --znacky data/znacky.geojson -o data/navrhy.csv
```

Uprav kódy a střed podle nové fotografie. Výběr může být prázdný. Volba `--znacky` přidá do `properties.znacky` seznam všech značení na stanovišti. Varianta `--obsahuje A22 E6` navíc vyžaduje oba kódy na stejném stanovišti. Sjednocuje mezery a úvodní nuly v číslu. Kódy v atributu `znacka` vrstvy 0 nemusí zahrnovat dodatkové tabulky. Pokud Python nedokáže ověřit certifikát ŘSD, klient pro tento server zkusí systémový `curl` se zapnutým ověřením TLS.

### Další přístupy a přímé dotazy

- [OpenStreetMap](https://www.openstreetmap.org/copyright) poskytuje podklady k cestám, stožárům a vodě. Používané služby jsou [Overpass API](https://overpass-api.de/api/interpreter), [druhá instance](https://overpass.private.coffee/api/interpreter) a [OSM API 0.6](https://api.openstreetmap.org/api/0.6/map.json). Overpass QL používá pro obdélník pořadí jih, západ, sever, východ. Parametr `bbox` OSM API má pořadí západ, jih, východ, sever. Před použitím ve filtrech převeď OSM JSON do GeoJSON.
- [ŘSD · SDZ](https://geoportal.rsd.cz/arcgis/rest/services/DZ/SDZ_app/MapServer) obsahuje body stanovišť 0, nosiče 1 a [tabulku jednotlivých značek 2](https://geoportal.rsd.cz/arcgis/rest/services/DZ/SDZ_app/MapServer/2). V tabulce hledej `nazev`, `TEXT_ZNAC`, `porcislo` a `DATUM_SBER`. Spoj `ID_ZNACENI` s `ID_STAN` vrstvy 0. Ověř společný výskyt hlavní a dodatkové značky a orientaci podle `AZIMUT`. [Prezentace ULS](https://geoportal.rsd.cz/arcgis/rest/services/PrezentaceULS/MapServer) poskytuje kilometráž 3, silnice pro motorová vozidla 22 a silnice I. třídy 24. Přes `/query` vyžádej `f=json`, `outFields=*` a pro prostorové vrstvy `outSR=4326`. Bod v evidenci může být posunutý, ověř jeho okolí na ortofotu.
- [ESA WorldCover 2021 v200](https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N48E015_Map.tif) má dlaždice po 3° pojmenované podle jihozápadního rohu. Použij třídu 10 pro stromy, 30 pro travní porosty a 40 pro zemědělské plodiny. Kategoriím vyhovuje převzorkování nejbližším sousedem.

## Letecké snímky a starší mapy

```sh
python scripts/zdroje.py objekty metadata 13 --stred 49.95 15.26 --sirka 600 -o data/listy.geojson
python scripts/zdroje.py ortofoto --stred 49.95 15.26 --sirka 600 --krok 0.5 --rok 2015 -o data/archiv.png
python scripts/zdroje.py ortofoto --stred 49.95 15.26 --sirka 600 --krok 1 --cenia historicke -o data/historicke.png
```

Nejdřív vyber dostupný rok podle polí `SM5` a `datum_aktualizace` ve vrstvě 13. Když výřez protíná více listů, mohou se termíny lišit. PNG doprovází světový soubor PGW s polohou **středu** prvního pixelu. V GIS přiřaď EPSG:5514.

| Podklad | Přístup a kontrola data |
|---|---|
| [Ortofoto ČR](https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer) | `MapServer/export` v EPSG:5514. Pro dlaždice v EPSG:3857 také [ORTOFOTO_WM](https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO_WM/MapServer) přes `tile/{z}/{řádek}/{sloupec}`. |
| [Archivní ortofoto ČR](https://geoportal.cuzk.gov.cz/WMS_ORTOFOTO_ARCHIV/WMService.aspx?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities) | WMS 1.3.0, `GetMap`, `CRS=EPSG:5514`, `LAYERS=RRRR`. Dostupnost roku pro celou službu nezaručuje pokrytí konkrétního listu. |
| [CENIA · historická ortofotomapa](https://gis.cenia.cz/mapcache/ortofotomapa_historicka/wms?SERVICE=WMS&REQUEST=GetCapabilities) | `--cenia historicke`, WMS 1.1.1, vrstva `orto`. Místní rok ověř ve [WFS](https://gis.cenia.cz/geoserver/ows?service=WFS&request=GetCapabilities) přes `GetFeature`, `version=1.0.0`, `typeName=ortofotomapa_historicka_roky:ortofotomapa_historicka_roky`, `propertyName=rok` a `bbox=xmin,ymin,xmax,ymax,EPSG:5514`. |
| CENIA · [II. vojenské mapování](https://gis.cenia.cz/mapcache/II_vojenske_mapovani/wms?SERVICE=WMS&REQUEST=GetCapabilities) a [III. vojenské mapování](https://gis.cenia.cz/mapcache/III_vojenske_mapovani/wms?SERVICE=WMS&REQUEST=GetCapabilities) | `--cenia ii` nebo `--cenia iii`, WMS 1.1.1, vrstvy `II_vojenske_mapovani` a `III_vojenske_mapovani`. Počítej s polohovou odchylkou historické kartografie. |
| [Esri World Imagery](https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer) a [Wayback](https://livingatlas.arcgis.com/wayback/) | Dlaždice `tile/{z}/{řádek}/{sloupec}`. [Katalog verzí](https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json) obsahuje `itemURL` a `metadataLayerUrl`. Pro použité úrovně 16–18 dotazuj vrstvu `23 − z` přes `/query` a ověř `SRC_DATE`, `SRC_DESC`, `SRC_RES` a `SRC_ACC` pro celý výřez. Datum vydání mozaiky se často liší od data pořízení podkladu. |

## Družicové snímky a stav vegetace

Pro hledání scén a získání pásem použij [druzice.py](../scripts/druzice.py) s příkazy `hledej` a `stahni`. Microsoft Planetary Computer nabízí [STAC vyhledávání](https://planetarycomputer.microsoft.com/api/stac/v1/search) podle `collections`, `bbox` ve WGS 84, `datetime` v UTC a `limit`. Zpracuj další stránky podle odkazu `rel=next`. Zapiš identifikátor každé scény a místní masku oblačnosti. Položka `eo:cloud_cover` popisuje celou scénu.

- [Sentinel-2 L2A](https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-2-l2a) používá `visual` pro barevný náhled, `B04` pro červené a `B08` pro blízké infračervené pásmo. Kontroluj `SCL` a zvlášť posuď stín, sníh a oblaky.
- [Landsat Collection 2 Level-2](https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2) má pásma `red`, `green`, `blue`, `nir08` a masku `qa_pixel`. Při výpočtu odrazivosti optických pásem použij měřítko 0,0000275 a posun −0,2. Vyřaď neplatné pixely.
- Výřez má adresu `https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/{západ},{jih},{východ},{sever}/{šířka}x{výška}.tif`. Parametry jsou `collection`, `item` a opakovaný `assets` pro jednotlivá pásma. Pro náhledy lze použít `.png` či `.jpg`. Masky nepřevzorkovávej bilineárně.
- NDVI je `(NIR − R) / (NIR + R)` z odrazivostí. Vyřaď nulový jmenovatel. Porovnej více polí, lesních hran a luk ve vícero termínech. Zelenost neurčuje výšku trávy a záběr z jiného dne neposkytuje přímé datum fotografie.

## Počasí a pravděpodobné období

```sh
python scripts/pocasi.py --stred 49.95 15.26 --od 2019-05-01 --do 2019-05-31 --hodiny 8 18 --oblacnost 80 -o data/pocasi.csv
```

1. [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) na `https://archive-api.open-meteo.com/v1/archive` vrací `hourly=cloud_cover,precipitation`, `models=cerra,era5`, `timezone=GMT`. CERRA má podle dokumentace omezené pokrytí od roku 1985 do června 2021. Ověř skutečná data v odpovědi.
2. Skript převádí UTC do `Europe/Prague` včetně změn času. Při volbě `--hodiny 8 18` posuzuje intervaly 8–9 až 17–18. Srážky jsou úhrnem předchozí hodiny, oblačnost odpovídá uvedenému konci intervalu. Obě časové meze jsou v CSV i s posunem vůči UTC.
3. Pro zataženou oblohu bez viditelného deště nech výchozí režim. S `--jasno` se místo oblačnosti hodnotí podíl jasné oblohy. Sloupec `oba_splnuji` vyžaduje u obou modelů nulové srážky a podíl alespoň 80 % nebo zadaný práh. Při chybějícím modelu zůstává prázdný.
4. Sloupec `shoda` je doplňkové spojité skóre. Pro každý úplný model vezmi podíl odpovídající oblohy v rozsahu 0–1 krát `exp(−srážky_mm / 0.5)`. Výsledkem je minimum dostupných hodnot. Měřítko 0,5 mm je pracovní předpoklad výpočtu. Skóre řadí podobné hodiny. Nepředstavuje pravděpodobnost pořízení fotografie. Odděl řádky s různými hodnotami `pocet_modelu`.
5. Ověř citlivost výběru na práh a porovnej více dnů i roků. Skutečné počasí se může lišit od hodnot v buňce modelu. Bez dalšího důkazu neuváděj jediný den nebo minutu. U snímků s deštěm či proměnlivou oblohou tento filtr nepoužívej.

Nezávislou kontrolu poskytují stanice. V [historických CSV ČHMÚ](https://opendata.chmi.cz/meteorology/climate/historical_csv/) vyber podle `metadata/meta1.csv` stanici s platným měřením, podobnou polohou a výškou. Další metadata jsou `meta2.csv` až `meta4.csv`. Používané cesty jsou `data/daily/precipitation/dly-{WIGOS}-SRA.csv`, `data/daily/sunshine/dly-{WIGOS}-SSV.csv` a `data/phenomena/ph-{WIGOS}.csv`. Denní úhrn neurčuje hodinu.

[NOAA Global Hourly](https://www.ncei.noaa.gov/data/global-hourly/access/) má také zrcadlo `https://noaa-global-hourly-pds.s3.amazonaws.com/{rok}/{stanice}.csv`. Příklad je [Pec pod Sněžkou, stanice 11643099999](https://noaa-global-hourly-pds.s3.amazonaws.com/2014/11643099999.csv). Kontroluj `DATE` v UTC, oblačnost `GF1`, trvání a množství srážek `AA1` a kód počasí `MW1`. Zohledni chybějící, nekvalitní a stopové hodnoty.

## Přiznání zdrojů

Ke každému zveřejňovanému výřezu připoj poskytovatele, produkt, datum či verzi, odkaz a popis úprav. Ověř podmínky konkrétního produktu včetně [podmínek Zeměměřického úřadu](https://geoportal.cuzk.gov.cz/Dokumenty/Podminky.pdf), [OpenStreetMap a ODbL](https://www.openstreetmap.org/copyright), [ESA WorldCover](https://esa-worldcover.org/) a [Open-Meteo](https://open-meteo.com/en/terms). U vrstev Esri zachovej také údaje o místním dodavateli snímku. Uživatelům předávej odkaz nebo postup získání dat, pokud nemáš ověřené podmínky jejich dalšího šíření.
