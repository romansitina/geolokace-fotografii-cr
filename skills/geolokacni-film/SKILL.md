---
name: geolokacni-film
description: Vytvoří nebo přestříhá krátký film o hledání místa z fotografie, série záběrů nebo hotového geolokačního rozboru. Podle stop v obraze navrhne konkrétní možnosti režie, hudby, délky a podrobnosti. Po volbě vyrobí MP4 s animovanými důkazy. Použij také pro přání „udělej z hledání detektivku“ či „něco jako Linie obzoru“. Samotný dotaz na místo patří geolokaci.
license: CC BY 4.0 pro vlastní obsah, MIT pro kód. Viz LICENSE.md.
---

# Geolokační film

Veď diváka od toho, čeho si může všimnout sám, k tomu, co se dá prokázat. Pracuj v jazyce uživatele. Rozliš zadání nového filmu, diskuzi o režii a úpravu existující verze. Při konkrétní úpravě zachovej ostatní volby a přeskoč už zodpovězené otázky.

## 1. Nejdřív se dívej

Otevři skutečné snímky včetně okrajů. Projdi předchozí závěry a dostupné podklady. Chybí-li obraz i použitelný rozbor, vyžádej si je, nabídky zatím nevymýšlej. U série rozliš různé pohledy, ořez, fotografii displeje a pomocné screenshoty.

Vyber dva až čtyři konkrétní prvky. U každého odliš, co skutečně vidíš, co by to mohlo znamenat a jak to otestuješ. Najdi jednu otázku, která příběh unese. Hledej i protimluv, zákryt nebo rozdíl mezi snímky. Všímej si světla, rytmu, materiálů a místa pro titulky. Výsledek předem neprozrazuj, pokud ho má divák odhalit.

## 2. Doporuč režii a počkej na výběr

Začni jednou až dvěma větami, co bys s **tímto** záběrem udělal a proč. Pokryj následující volby v krátkých otázkách. Vynech to, co už uživatel zadal. U každé nabídni dvě až tři odlišné, proveditelné varianty. První je tvoje doporučení a všechna doporučení dohromady tvoří soudržný film. Zdůvodnění zkrať na detail ze záběru a jeho účinek ve filmu. Pokud by šla tvůrčí nabídka beze změny přilepit k jiné fotce, přepiš ji. Inspiruj se [ukázkami režijních voleb](references/volby.md), když hledáš vhodný kontrast.

Nejdřív se zeptej na způsob promítání. Pokud zásadně ovlivní režii, počkej na tyto odpovědi a teprve podle nich sestav druhou sadu. Jinak můžeš vše nabídnout najednou.

- **Účel a publikum.** Kde, pro koho a v jaké situaci film poběží? Nabídni konkrétní použití. Příspěvek na síti musí být srozumitelný i bez zvuku, na plátně potřebuje publikum dobře čitelné popisky. Pro ukázku v repozitáři nabídni **GitHub README** s jediným čitelným důkazem v každém záběru a [malou kopií pro přehrávač](references/vyroba.md#github-readme) na šířku 16∶9 při 1280 × 720.
- **Orientace a poměr stran.** Nabídni vhodné formáty, např. 16∶9 na šířku, 4∶5 pro příspěvek nebo 9∶16 na výšku. Vysvětli, co se stane s konkrétním motivem, mapou a grafem. Nepřebírej automaticky orientaci fotky ani minulého filmu.
- **Rozlišení.** Uveď skutečné rozměry v pixelech podle zvoleného poměru stran. Pokud orientaci teprve vybírá, nabídni např. delší stranu či kvalitu s příklady pro každou variantu. Zohledni detail zdroje, grafiku a velikost souboru. Když uživatel uvede jen platformu, navrhni kompatibilní rozměry při zachování jeho formátu a před výrobou je pojmenuj.

Potom nabídni tvůrčí volby pro zamýšlený způsob sledování.

- **Režie a úvod.** Čím začít, co nechat diváka najít, jak odkrýt další vrstvu. Pojmenuj konkrétní první záběr a střih.
- **Zvuk.** Ze struktury obrazu odvoď barvu, puls a okamžik hudebního zlomu. Nabídni slyšitelně rozdílné možnosti, včetně ruchů nebo ticha, pokud se hodí. Samotný název žánru nestačí.
- **Délka.** Uveď skutečné časy a co se do kratší či delší verze vejde nebo co vypadne. Přizpůsob je množství použitelných stop.
- **Míra důkazu.** Dej vybrat, které konkrétní vztahy, neúspěchy, výpočty a komentáře uvidíme. Slibuj jen dostupné nebo reálně ověřitelné vrstvy.
- Další volbu přidej jen tehdy, když změní výsledek, třeba jak zacházet s pointou nebo kterou fotkou začít.

Použij dostupné rozhraní pro otázky s možnostmi (v Codexu např. `request_user_input_async`). Využij jeho vlastní volný vstup u každé otázky. Jinak napiš v chatu číslované otázky s písmeny a výslovně nabídni vlastní odpověď i kombinace. Stačí i „všechno první“ nebo „nech to na tobě“. Nežádej uživatele, aby vymýšlel scénář.

U nového filmu bez předchozích voleb **počkej na odpověď**. Předvolba ani uplynulý čas nejsou výběr. Mezitím lze prověřit soubory a připravit prostředí. Pokud rozhraní neumí čekat, ukonči tento krok otázkami. Při výslovném zadání bez otázek nebo delegování režie použij vlastní doporučení. Zadané preference včetně volného textu mají přednost. U dílčí odpovědi doplň zbytek v jejím duchu a stručně shrň výsledný střih. Další kolo potřebuješ jen při skutečném rozporu. Pokračuj rovnou k výrobě, pokud uživatel nechce pouze návrh.

## 3. Zajisti důkazy

- Navazuj na dostupný rozbor. Pokud polohu teprve hledáš v ČR, použij dostupný skill `geolokace-fotografii-cr` (v tomto pluginu vedle skutečného adresáře tohoto skillu). Zaznamenávej i zamítnuté varianty, měření, jejich jednotky, podklady a licence. Bez něj využij doložené podklady a vlastní ověřitelné porovnání. Chybějící rozhodující vstup si vyžádej jen tehdy, když jej nedokážeš získat sám.
- Z každé scény musí být jasné, co ji vyvolalo a co změnila. U slepé uličky ukaž konkrétní rozpor. Zpětně prověřenou alternativu pojmenuj jako dodatečný test. Žádné smyšlené souřadnice, simulované výsledky hledání, efektní falešné rovnice ani automatický vítěz jen podle nejmenší chyby. Při nejistotě zakonči film oblastí, kandidáty nebo nezodpovězenou otázkou.
- Rozliš místo kamery a fotografovaný objekt, bod a oblast, rozdíl v pixelech a vzdálenost v metrech. Při srovnání registruj snímky, ohlídej perspektivu, masky a shodnou stupnici. Přiznej změněné pořadí, časovou kompresi, interpolaci a rekonstrukci, pokud by mohly diváka zmást. Chraň soukromí i v titulcích a metadatech. Fotky nezveřejňuj.

## 4. Vyrob a ověř film

Přečti [postup výroby a formát střihu](references/vyroba.md). Ve vlastní pracovní složce mimo instalaci ulož plán včetně časů, vstupů a hudebních značek. Pro výsledný styl sestav vlastní střih. Přiložené skripty vykreslí obraz a složí synchronní zvuk, lze je doplnit vlastním záběrem, mapou či hudbou. Neomezuj uživatelův nápad na předvolby.

Umožni přečíst původní záběr a pochopit otázku dřív, než spustíš výpočty. Zachovej čas na čtení i během rychlé montáže. Důležité nálezy nech doznít. Vrať se k úvodnímu motivu a ukaž, co se změnilo. Uveď původ podkladů a hudby.

Prohlédni náhledy i hotový export, zkontroluj zvuk a oprav nalezené vady. Předej odkaz na skutečně přehratelný film, jeho délku a důležité předpoklady nebo omezení. Samostatnou hudbu či menší kopii přidej podle potřeby. Ponech plán pro následné změny a původní verze zachovej. Při technické překážce zkus jinou dostupnou cestu a přesně rozliš, co je vyrenderováno.
