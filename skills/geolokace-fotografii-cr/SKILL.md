---
name: geolokace-fotografii-cr
description: Určuje místo pořízení fotografie české krajiny z map, výškopisu ČÚZK, obzoru, cest, vody, vedení a dalších orientačních bodů. Použij při hledání místa v Česku, ověření kandidáta, rekonstrukci výhledu, překryvu hřbetů a vrstevnic, odhadu období pořízení nebo přípravě srovnání a PDF. Nepoužívej k identifikaci osob ani mimo ČR.
license: CC BY 4.0 pro vlastní obsah, MIT pro kód. Podrobnosti viz LICENSE.md.
---

# Geolokace fotografií české krajiny

Pracuj česky. Cílem je odhadnout, odkud a kam mířil fotoaparát. Zjisti, které nezávislé znaky polohu podporují, které jí odporují a jak snadno by stejný výsledek vznikl jinde. Neodvozuj přesnou polohu ze samotného dojmu.

## Příprava

- Používej snímky od uživatele a mapová, výšková, družicová a meteorologická data. Nehledej zdrojové video, texty o výletu, shodné fotografie ani osoby. Neposílej cizím službám snímek, údaje o lidech ani EXIF. Datovým službám předávej jen potřebný prostorový a časový dotaz. Ve veřejném výstupu chraň přesnou polohu soukromého bydliště.
- Kód a podklady hledej vedle tohoto souboru. Výpočty a výstupy ukládej do pracovní složky mimo instalaci. Příklady v příručkách používají cesty od kořene skillu. Z jiné složky použij absolutní cesty ke skriptům.
- Prostředí pro výpočty připrav sám. Použij Python 3.11 nebo novější. Pokud chybí, zkus ho získat dostupným správcem prostředí. Ověř knihovny z `requirements.txt`. Pokud některá chybí, vytvoř mimo instalaci skillu virtuální prostředí a nainstaluj do něj závislosti z tohoto souboru. Všechny skripty spouštěj stejným interpretem. Knihovnu `rasterio` doplň jen pro převod dlaždic Copernicus nebo čtení GeoTIFF.
- Ověř přístup k datovým službám. Bez sítě pracuj s dostupnými soubory. Pokud prostředí neumožňuje výpočty, popiš viditelné znaky a ověřitelné hypotézy. Vždy uveď, co skutečně proběhlo.
- Zkontroluj orientaci, EXIF a ořez nástrojem `scripts/snimek.py`. Údaj v rozhraní galerie patří zobrazenému záběru. Při slepém testu vynech GPS, popisek místa a odhalený čas z vyhledávání a použij je až ke kontrole.
- U každého snímku odděl pozorování od interpretace. Poznamenej si také obrazové rozměry, zakryté části a zda jde o panorama. Druhou fotku považuj za samostatnou kameru, dokud společné body neprokážou návaznost.

## Hledání a ověření

1. **Vymez oblast.** Zemi ber jako pracovní předpoklad, pokud ji uživatel nepotvrdil. Prioritu dej vzácné kombinaci znaků. Je-li obzor krátký, začni tvarem cesty, břehu, rozhraním polí, typem stožáru nebo geometrií blízké skály. Zapiš rozsah hledání. Pokud uživatel nechce napovídat, pokračuj bez dalších otázek.
2. **Vyber podklady.** V [katalogu zdrojů](references/zdroje.md) ověř službu, vrstvu, jednotky a stáří. Použij `scripts/zdroje.py`. Holý reliéf DMR 5G a povrch DMP porovnávej odděleně. U změněné krajiny zkontroluj i historickou mapu a rok snímkování. Zaznamenej výpadky a neúplné stránky dotazů.
3. **Vytvoř kandidáty.** Pro vodu a vedení, skály a pěšiny, louky a stromy nebo silnice a značky zvol [prostorové filtry](references/filtry.md) v `scripts/filtry.py`. Pro otevřenou krajinu použij i [družicové vyhodnocení](references/druzice.md). Vrať do výběru část vyloučených míst, uvolni jeden práh a zkus alternativní vysvětlení. Barvu půdy, výšku trávy a osvětlení ber jako slabé znaky.
4. **Porovnej terén.** Podle [výpočetního postupu](references/algoritmy.md) můžeš pro vzdálené hřebeny použít `scripts/copernicus.py`. Připrav profil obzoru, vyluč překážky a hledej kamery pomocí `scripts/obzor.py`. Uchovej více prostorově rozdílných výsledků. Zpřesni jejich okolí na jemnější mřížce. Bez použitelného obzoru pracuj s kontrolními body a pohledy z konkrétních stanovišť. Nespoléhej na nízkou chybu hladkého hřebene.
5. **Ověř jiným znakem.** Část bodů si odlož před laděním. Nástrojem `scripts/kamera.py` promítni mapové body a porovnej předpověď s měřením. Ověř viditelnost v terénu, vzájemné vzdálenosti a pořadí objektů. Pokud sedí mnoho míst, označ výsledek jako nejednoznačný. Přesnost v pixelech po přizpůsobení kamery není chyba v metrech.
6. **Vykresli výhled.** Pomocí `scripts/teren.py` vytvoř pohled z dat, průhledné čáry, překryv a odkaz na Mapy.cz. Zachovej shodnou perspektivu a stejné rozměry snímků. Vysvětli rozdíl mezi hranou lesa, geometrickým hřbetem a vrstevnicí, přiznej případné zákryty nebo konec výřezu. Do modelu nekresli chybějící znaky podle fotografie.
7. **Datování přidej na vyžádání.** Začni EXIF, pak řadou archivních snímků, změnami lesa, stavem polí a fenologií. `scripts/pocasi.py` použij až na konci. Porovnej více období a časových oken. Odhad z reanalýzy nevydávej za okamžik expozice. Přiznej neshodu s dodatečně doloženým časem.

## Předání výsledku

- Začni nejlepším podloženým závěrem nebo tím, že zatím chybí rozhodující znak. Uveď jistotu, rozsah nejistoty a podle situace směr od zeměpisného severu, zorné pole, souřadnice WGS 84 a odkaz na Mapy.cz. Nezaměň polohu cíle s polohou pozorovatele.
- Stručně popiš očíslované kroky, prohledané území, zdroje, nejbližší alternativu, co sedí a co ne. Odděl měřené, odvozené a převzaté hodnoty. U neověřeného kandidáta neslibuj přesný bod ani procenta.
- Při požadavku na vizualizaci či zprávu použij [návod k výstupům](references/vystupy.md) a `scripts/zprava.py`. Doplň vlastní vysvětlení a zdroje do šablony. Otevři výsledný JPG, zkontroluj čitelnost PDF a funkci porovnání v HTML. Předávej jen požadované veřejné výstupy, bez pracovních dat.
