# Od voleb k hotovému filmu

## Pracovní postup

1. Připrav vlastní pracovní adresář mimo instalaci. Proměnnou `FILM` nastav na absolutní cestu ke složce tohoto skillu. Použij Python 3.11+, knihovny z `$FILM/requirements.txt` a nástroje FFmpeg s libx264, AAC a ffprobe. Chybějící knihovny doinstaluj do pracovního virtuálního prostředí. Pro hledání v českém výškopisu použij i závislosti geolokačního skillu. Na Linuxu může Skia vyžadovat systémovou knihovnu libGL.
2. Ulož podklady a jejich původ. Obrázky ponech v původním rozlišení. Mapu vykresli ze skutečných dat, poskládej celkový a detailní pohled ve stejné projekci. Body i trasy převeď do pixelů dané mapy. Při zvětšování nenechávej v obraze neplatné měřítko. Neopírej důkaz o polohu, kterou jsi na podkladu jen odhadl okem.
3. Napiš časový plán `film.json`. Nejprve stanov, jakou jedinou věc má divák z každého záběru pochopit. Opakování téhož obrazu je účinné, pokud na něm podruhé uvidí něco nového. Nech zpravidla 3–5 sekund na krátký komentář a déle na srovnání. Při nedostatku času vynech vedlejší otázku. Omez počet střihů na začátku. Na displeji ukaž rám, pak narovnej perspektivu. Při širokém originálu na výšku nejdřív ukaž celý snímek a teprve poté detail.
4. Výrobu a kontrolu proveď sám. Příklady předpokládají aktuální pracovní složku s plánem. Vlastní jména výstupů verzuj.

```sh
python "$FILM/scripts/film.py" film.json nahled.jpg
python "$FILM/scripts/film.py" film.json prechody.jpg --at 0 4.2 7.8 12
python "$FILM/scripts/film.py" film.json film-v1.mp4 --wav hudba-v1.wav
```

První příkaz vezme středy scén. Druhý přizpůsob okamžikům, které potřebuješ zkontrolovat. Třetí syntetizuje zvuk, připraví kapitoly a exportuje H.264 s AAC. Samostatný WAV je volitelný. Při změnách se soustřeď na zadanou část a zkontroluj také synchronizaci navazujících záběrů. Pro rychlejší zkoušku zmenši `size` ve stejném poměru stran.

## GitHub README

Pro přehrávání v textu repozitáře navrhni 16∶9, výrazný první snímek a krátké titulky srozumitelné i bez zvuku. Čitelnost popisků a čar ověř i při poloviční šířce. S délkou filmu klesá dostupný datový tok. Jemné pohyblivé zrno a rychlé průlety nad mapou proto používej střídmě.

```sh
python "$FILM/scripts/github.py" film-v1.mp4 film-readme-v1.mp4
```

Z hotového filmu se zvukem vytvoříš kopii 1280 × 720 při 30 fps. Jiný poměr stran skript doplní černými pruhy. Délku určuje obraz, delší zvuk se ořízne a kratší doplní tichem. Dva průchody H.264 a stereo AAC míří pod 9,5 MB s rezervou pro [limit příloh na bezplatném tarifu](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/attaching-files). Skript ověří velikost, parametry a dekódování. Zkontroluj i obraz a zvuk malé kopie a předej ji s přesnou velikostí.

Export končí místním souborem. Samotné přiložení ve webovém editoru GitHubu už soubor odesílá, proto potřebuješ výslovný pokyn k nahrání. Pro vložení přetáhni MP4 do editoru, v README ponech [samotnou adresu přílohy v samostatném odstavci](https://github.com/orgs/community/discussions/209976) a ověř náhled. Relativní cesta k souboru v repozitáři přehrávač nezajistí.

## Střih

Časy jsou v sekundách. **Začátky scén a značky v music se měří od začátku filmu. Ostatní časy uvnitř scény se měří od začátku té scény.** Podklady jsou relativní k umístění plánu nebo mají absolutní cestu. Vyrob plán podle fotky sám. Uživatele o JSON nežádej.

Příklad formátu pro výřez zatáčky na fotce 1200 × 675 a ortofoto 1600 × 900. Čísla, texty a podklady nahraď vlastními ověřenými údaji. Jde o výřez postupu, pokračuj dalšími scénami až k závěru.

```json
{
  "title": "Za zatáčkou",
  "duration": 18,
  "size": [1920,1080],
  "fps": 30,
  "palette": ["071217","F5F6F1","FF8051","8CE2EF"],
  "music": {"style":"dubstep","key":"D","bpm":140,"seed":17,
            "drops":[12],"hits":[7.2,8.1]},
  "scenes": [
    {"start":0,"image":"foto.jpg","chapter":"Fotografie"},
    {"start":5,"image":"foto.jpg","center":true,"kicker":"První stopa",
     "title":"Kam mizí silnice?",
     "camera":[[0,1,600,337.5],[1.5,1,600,337.5],[6,1.3,537,400]],
     "marks":[{"point":[350,513],"at":2.2,"label":"Krajnice","offset":[150,-120]}],
     "paths":[{"at":3.1,"duration":2,"points":[[490,610],[405,554],[350,513],[354,490]]}]},
    {"start":12,"image":"ortofoto.png","fit":"cover","fade":0,
     "title":"Stejný oblouk?","caption":"Porovnáme, kde se cesta stáčí doleva.",
     "camera":[[0,1,800,450],[5,1.6,672,520]]}
  ]
}
```

- Povinné jsou `duration` a `scenes`. Časy `start` rostou od nuly, délka scény je dána dalším začátkem nebo koncem filmu. Výchozí export má 1920 × 1080 při 30 fps. Pro mobil zkus 1080 × 1920. Oba rozměry jsou sudé. `palette` v hexadecimálním RGB určuje pozadí, text a dvě kontrastní barvy. Písmo Source Sans 3 je přibaleno. Volitelný `credits` uloží do metadat filmu původ dat, autory, úpravy, odkazy na licence a poznámku k rekonstrukci. Povinné viditelné atribuce uveď i v obraze.
- `image` je fotka, mapa, výkres nebo model. Místo něj můžeš vložit `frames` se seznamem cest k hotovým snímkům v tempu filmu, například k vlastnímu průletu nad terénem. Poslední snímek zůstane do konce scény. U 3D záběru pohybuj kamerou ve skutečném modelu a zkontroluj shodu cílové projekce s fotkou. Vlastní grafiku a přechody lze také vytvořit v pracovní kopii skillu, např. rozšířit `Obraz.scena` v `obraz.py`.
- `fit` je `contain` (celý obraz) nebo `cover` (ořez na formát). `camera` je pole klíčů [čas, násobek základního přizpůsobení, střed x, střed y]. Souřadnice jsou v pixelech zdroje po otočení podle EXIF, počátek vlevo nahoře. Zkontroluj okraje při pohybu. Pro narovnání místo kamery použij `"rectify":{"from":4,"to":7,"corners":[[5,133],[1252,145],[1171,792],[68,790]]}`. Změř čtyři skutečné rohy od levého horního po směru hodinových ručiček. Cílem je celý rám, proto dodrž skutečný poměr stran displeje.
- `wipe` s klíči `image`, `from`, `to` odhalí druhý obrázek zleva. U ověřovacího překryvu nejprve sjednoť rozměry a projekci. Změnu stanoviště vždy pojmenuj. `fade` je vstupní prolnutí v sekundách (obvykle 0,32, pro střih 0). `dim` v rozsahu 0–1 potlačí pozadí.
- `marks` a `paths` sledují transformaci prvního obrazu. Každá položka může mít `color`, `at` a `until`. Bod má `point` a volitelný `label`. `offset` je posun začátku štítku od bodu, měřeno na plátně s kratší stranou 1080. Čára má `points` a dobu vykreslování `duration`. Při zákrytu použij více oddělených čar. Spojování nepozorovaných úseků vytváří falešný důkaz.
- `chapter` přejmenuje kapitolu. Vynech spoilery i v navigaci. `kicker` je malý nadpis, `title` hlavní otázka, `center` zarovná oba na střed. Dole je `caption` a drobný `credit`. Nech nejvýše dva řádky s ručním zalomením přes `\n`. U grafu použij jednořádkový titulek. `text_at` odloží zobrazení textu. `comments` střídá titulky, např. `[[0,4,"Hráz by měla být vpravo."],[4,9,"Tady ji ale vidíme vlevo."]]`. Mimo intervaly se vrátí `caption`.

## Měřený obzor a zvukové značky

Animuj jen výpočet, který se pro daný obraz hodí. Bez měřitelného horizontu dej přednost například trase břehu nebo průsečíku směrů. Při použití českého výškopisu můžeš přepočítat kamery exportované při geolokaci. `--geo` je cesta ke kořeni skillu geolokace-fotografii-cr, vynech ji při instalaci vedle sebe. Při hotových CSV počítá filmový skill samostatně.

```sh
python "$FILM/scripts/profily.py" obzor.csv a/profil.csv b/profil.csv --rozmer 1200 675 -o profily.json
python "$FILM/scripts/profily.py" obzor.csv kamera-3.json kamera-1.json --model teren.npz --rozmer 1200 675 --geo "$GEO" -o prepocet.json
```

CSV má hlavičku `x,y`, x jsou celočíselné sloupce od 0. Chybějící y nech prázdné. Použij stejnou kamerovou projekci a rozměry jako pro obrazové body. Měření zkontroluj přes fotku. Odstraň jen doložené překážky a odlesky. Vyhodnocuje se průměr absolutních svislých rozdílů na společných sloupcích. Při rozdílném pokrytí zkontroluj `count` a pro férové srovnání použij společnou masku. Pořadí variant odpovídá argumentům, nikoli pořadí podle odchylky. Výsledek nemusí odpovídat skóre použitému při vyhledávání.

Scéna může mít pouze `profiles` nebo také obrázek na pozadí. V plánu se dvěma profily je příkladem čtyřsekundová scéna `{"start":12,"profiles":"profily.json","title":"Který obzor sedí?","rates":[[0,4,0.5]],"ticks":true}`. Legendu lze přepsat přes `legend` se dvěma popisky. Bez `rates` se všechny profily rovnoměrně rozmístí. Při `ticks: true` uveď `rates`, aby měl zvuk stejnou časovou osu. Každá trojice je [začátek včetně, konec mimo, počet profilů za sekundu]. Počet okamžiků musí souhlasit s daty a každý profil musí mít vlastní snímek. Nevkládej stejné tiky podruhé do `music`.

## Hudba a tempo

- `music.style` je `ambient` (výchozí, komorní klavír a smyčce), `piano` (samostatný klavír), `dubstep` (hluboká modulovaná basa a půlený rytmus) nebo `none` (pouze vyžádané ruchy, bez značek ticho). `bpm` určuje tempo, `key` základní tón jako D či Bb, `intensity` sílu od 0 do 1, `seed` opakovatelnou variantu. Samotná změna seedu nenahradí vlastní kompozici.
- U `piano` můžeš napsat vlastní motiv do `music.notes`. Každý tón je [čas od začátku filmu, počet půltónů nad základním tónem, délka v sekundách, síla 0–1]. Třeba `[[0,24,2.4,0.22],[0.8,31,1.8,0.17],[1.6,39,2,0.19]]`. Časování a dynamiku pak určují přímo noty. Při vlastní partituře vynech `drops` a `breaks`. Ruchy a tikání zůstanou.
- `drops` spustí silnou pasáž, `breaks` ztišení. Bez obou polí přicházejí na 30 a 90 procentech délky. `"drops":[]` automatiku vypne. `hits` je seznam časů krátkého cvaknutí, `ticks` seznam trojic jako u grafu, tentokrát od začátku filmu. Veškeré značky uvažuj podle střihu. Zlom patří tam, kde se mění poznání diváka.
- Jiný styl, ruchy konkrétního prostředí nebo vyžádanou řeč vytvoř zvlášť. Hotový vlastní mix zadej do kořenového `audio` jako cestu k souboru místo syntézy. Při tom vynech `--wav`. Delší audio se ořízne, kratší doplní tichem. Pro mezistopu použij `python "$FILM/scripts/skladba.py" film.json mezistopa.wav`. Syntetické ruchy popiš jako zvukový design. Neupravuj uživatelovy zdroje.

### Pokud si uživatel vybere náladu Hloubky

U dvou záběrů z televize fungoval film dlouhý 108 s. Celou fotografii držel 6 s včetně čtyř značek. Do 9,2 s se vyrovnala perspektiva. Otázka zůstala přes změnu pohledu přibližně 10 s. Měření začalo po 21 s. Mapa a první drop přišly v 30 s. Dvě slepé uličky měly každá přes pět sekund a vždy ukázaly důvod vyloučení. Od 58 s se za tikání vystřídalo 331 profilů při 30 fps. Pro přesně tento počet vycházejí lokální `rates` na `[[0,3,1],[3,6,3],[6,9,10],[9,18.6333333333,30]]`. Při nalezení shody přišlo krátké ticho, zpřesnění, terénní řez a průlet k místu. Hudba měla `"drops":[30,67,89],"breaks":[58,76.63,102]`. To je inspirace pro rytmus. Počty, místa, hudbu i intervaly odvoď z nového případu.

## Kontrola

Skript kontroluje počet snímků, rozměry, délku zvuku, kapitoly a dekódování exportu. Otevři také skutečné náhledy a výřezy z hotového videa. Zkontroluj čas na přečtení, diakritiku, zákryty, kontrast, výšku mobilních titulků, okraje, pravdivost měřítek i přechod do posledního záběru. Poslechni začátek, přechod do plné intenzity a konec. Ověř slyšitelnost tiků, absenci přebuzení a že změna hlasitosti není rušivá. Použij poctivý popis provedené kontroly.
