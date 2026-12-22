# Geolokace fotografií české krajiny

Plugin `geolokace` obsahuje dva skilly. První [hledá místo pořízení fotky](#co-skill-dělá), druhý z pátrání [vytvoří krátký film](#geolokační-film).

**Kde se kochal doktor Skružný?**

[![Záběr z filmu Vesničko má středisková vedle výhledu vypočteného z výškopisu ČÚZK](galerie/vesnicko.jpg)](galerie/vesnicko.jpg)

Na silnici [mezi Křečovicemi a Strážovicemi](https://mapy.cz/letecka?source=coor&id=14.503174%2C49.720624&x=14.503174&y=49.720624&z=19). I po posunu kamery o sedm metrů vypadal obzor skoro stejně. Rozdíl prozradil až kříž u silnice.

[**Celý rozbor v PDF**](galerie/vesnicko.pdf) · [Model povrchu](galerie/vesnicko-model.png) · [Překryv hřbetů](galerie/vesnicko-prekryv.png) · [Porovnání s posuvníkem (HTML)](galerie/vesnicko.html)

## Mrtvé jezero

**Kde stojí ti dva čundráci?** Na fotce sahá voda až k hrázi. Na leteckém snímku z roku 2024 je břeh jinde.

https://github.com/user-attachments/assets/f458b72d-8b49-4a26-be59-9e45156c82b0

*Film se zvukem · 1 min* · [Jak vytvořit vlastní film](#geolokační-film) · [Původní fotka](galerie/jezero-foto.jpg) · [Rekonstrukce výhledu](galerie/jezero.jpg) · [Údolí v letech 1953 až 2024](galerie/jezero-v-case.jpg)

## Co skill dělá

Z jedné nebo více fotek české krajiny odhadne, **kde fotograf stál a kterým směrem se díval**.

1. V mapách hledá stejnou kombinaci objektů jako na fotce, třeba hráz, stožár a vedení přes vodu.
2. Z výškopisu ČÚZK spočítá výhled z každého vybraného místa a porovná ho s obzorem na fotce.
3. Odhad ověří podle bodů, které při hledání nepoužil. Ukáže místo na Mapy.cz a vysvětlí, jak jistý je výsledek a která další místa připadají v úvahu.

Na přání zakreslí do fotky hřbety a vrstevnice, připraví srovnání v HTML nebo rozbor v PDF. Z archivních snímků a počasí může odhadnout i období pořízení.

## Geolokační film

[`$geolokacni-film`](skills/geolokacni-film/SKILL.md) vypráví, jak se podařilo místo najít. Přilož jednu nebo víc fotek, případně pokračuj v chatu s hotovým rozborem.

> $geolokacni-film Udělej z našeho pátrání minutovou detektivku pro GitHub README. Prvních šest sekund nech celou fotku. Ukaž i stopu, která nás svedla z cesty. Než začneš, nabídni mi pár možností.

1. **Vybereš formát.** Skill se zeptá, kde a pro koho film poběží. Podle toho doporučí orientaci, poměr stran a rozlišení. Co už ví ze zadání, přeskočí.
2. **Vybereš režii.** Podle detailů v záběru navrhne úvod, hudbu nebo ruchy, délku a míru technických podrobností. První možnosti tvoří doporučenou verzi. Stačí odpovědět „všechno první“, zkombinovat návrhy nebo napsat vlastní nápad.
3. **Dostaneš MP4 s kapitolami.** Film může ukázat hledání na mapě, zamítnuté hypotézy i porovnání obzoru s modelem. Pro [GitHub README](skills/geolokacni-film/references/vyroba.md#github-readme) umí připravit kopii 1280 × 720 do 9,5 MB.

V [Mrtvém jezeře](#mrtvé-jezero) radar nejdřív zaměří batohy a spacáky v igelitu. Pak se na fotce vykreslí stožár, dráty a roh hráze. Na leteckém snímku z roku 1953 se zvýrazní dva domy. Když je na snímku z roku 2010 zakryje voda, hudba na okamžik utichne.

## Instalace

**V Codexu nebo Claude Code** nainstaluješ oba skilly jedním pokynem.

> Přidej `romansitina/geolokace-fotografii-cr` z GitHubu jako marketplace a nainstaluj plugin `geolokace`.

**Pro samostatnou instalaci** stáhni příslušný ZIP a nahraj ho do [ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) nebo [Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

- [Geolokace fotografií české krajiny (ZIP)](https://github.com/romansitina/geolokace-fotografii-cr/raw/refs/heads/main/balicky/geolokace-fotografii-cr.zip) pro hledání místa a ověření výhledu.
- [Geolokační film (ZIP)](https://github.com/romansitina/geolokace-fotografii-cr/raw/refs/heads/main/balicky/geolokacni-film.zip) pro film z hotového rozboru. Pokud má agent místo teprve najít, nahraj oba balíčky.

K výrobě filmu potřebuje agent Python 3.11 nebo novější, [knihovny pro film](skills/geolokacni-film/requirements.txt), FFmpeg a ffprobe. [Postup výroby](skills/geolokacni-film/references/vyroba.md) popisuje i vlastní střih a zvuk.

Pro výpočty potřebuje agent možnost spouštět kód a pro stažení map přístup k internetu. V novém chatu přilož fotku a zkus třeba tohle zadání.

> Odkud je tahle fotka? Ukaž mi místo na mapě, porovnej obzor s výhledem z modelu a vysvětli, jak přesně se dá místo určit.

## Další ukázky

### Louka ve Slemeně u Dolní Kalné

[![Výhled z louky s tyrkysovým obrysem lesa, oranžovým hřbetem a bílými vrstevnicemi](galerie/slemeno-prekryv.png)](galerie/slemeno-prekryv.png)

Dva výběžky lesa a okraj pole pomohly určit [místo na louce](https://mapy.cz/letecka?source=coor&id=15.66072%2C50.54581&x=15.66072&y=50.54581&z=17) s přesností na desítky metrů. Odhad data nevyšel.

[**Rozbor v PDF**](galerie/slemeno.pdf) · [Původní fotka](galerie/slemeno-foto.jpg) · [Dva modely povrchu](galerie/slemeno.jpg) · [Porovnání s posuvníkem (HTML)](galerie/slemeno.html)

| Mrtvé jezero u Debrného | Pastvina u Lachova |
|---|---|
| [![Stožár nad jezerem a rekonstrukce původní hladiny](galerie/jezero.jpg)](galerie/jezero.jpg) | [![Profil Krkonoš a poloha komína a dvou stožárů](galerie/lachov.jpg)](galerie/lachov.jpg) |
| Stožár, vedení a roh hráze potvrdily [výhled ze svahu](https://mapy.cz/letecka?source=coor&id=15.95976%2C50.60157&x=15.95976&y=50.60157&z=17). [Archivní snímky](galerie/jezero-v-case.jpg) vysvětlují, proč dnes břeh vypadá jinak. | Profil Krkonoš, komín a dva stožáry ukazují na [cestu mezi Lachovem a Bohdašínem](https://mapy.cz/letecka?source=coor&id=16.20203%2C50.58647&x=16.20203&y=50.58647&z=17). |
| [Původní fotka](galerie/jezero-foto.jpg) | [Původní fotka](galerie/lachov-foto.jpg) |

| Polní cesta v Horní Kalné | Zatáčka na I/13 u Vrskmaně |
|---|---|
| [![Tři vrcholy Krkonoš a směr polní cesty](galerie/kalna.jpg)](galerie/kalna.jpg) | [![Zatáčka na fotografii a v modelu silnice](galerie/silnice.jpg)](galerie/silnice.jpg) |
| Tři vrcholy Krkonoš a borovice u cesty ukazují na [místo pod Předpeklím](https://mapy.cz/letecka?source=coor&id=15.62234%2C50.57506&x=15.62234&y=50.57506&z=17). | Tvar zatáčky a pět čar na vozovce nejlépe sedí na [úsek z Chomutova na Most](https://mapy.cz/letecka?source=coor&id=13.51242%2C50.51253&x=13.51242&y=50.51253&z=18). |
| [Původní fotka](galerie/kalna-foto.jpg) | [Původní fotka](galerie/silnice-foto.jpg) |

Soubory HTML s posuvníkem stáhni přes **Download raw file** a otevři v prohlížeči.

---

[Jak skill postupuje](skills/geolokace-fotografii-cr/SKILL.md) · [Datové zdroje](skills/geolokace-fotografii-cr/references/zdroje.md) · [Licence a původ ukázek](LICENSE.md) · [Údržba](CONTRIBUTING.md)
