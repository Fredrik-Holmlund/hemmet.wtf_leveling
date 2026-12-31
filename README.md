# HEMMET – levelingresan

Guildens sida inför WoW Forever: hela guilden på en tavla, dag för dag, med kronor,
achievements, statistik, topplistor, gruppsök och armory. All data kommer från Blizzards API.
Tills HEMMET finns i spelet testas allt mot hardcore-guilden Frienship på Stitches.

Release i EU: **5 november 2026 kl 00:00 svensk tid** (4 nov 15:00 PST). Rekryteringssidan och demon räknar ner mot det i heron; levelingsidan har ingen nedräkning.

## Kör den lokalt

Dubbelklicka `scripts/lokal-server.bat`, eller:

```bash
python scripts/serve.py
```

Öppna http://localhost:5173 (http, inte https). Servern skickar "no-cache", så en ombyggd sida syns direkt.

## Så hänger det ihop

```
fetch_hemmet.py  →  data/hc/          (Blizzards API, var 30:e minut)
build_hemmet.py  →  hemmet/index.html (mall + app.js + datan inbakad)
build_dist.py    →  dist/             (det som laddas upp)
```

| Fil | Vad den gör |
|---|---|
| `hemmet/hemmet.template.html` | Sidans HTML och CSS |
| `hemmet/app.js` | Allt beteende: tavlan, tidslinjen, kronor, achievements, statistik, topplistor, gruppsök, armory |
| `hemmet/index.html` | Byggd sida (skrivs över vid varje bygge, redigera inte) |
| `hemmet/ach/` | Spelets grafik: achievement-ramar, ikoner, zonbilder, ögat, stenen, bannern, lådan |
| `hemmet/renders/` | Helkroppsbilder för dem som står på en pall (byggs ur `data/hc/renders/`) |
| `scripts/fetch_hemmet.py` | Hämtar roster, profiler, gear, rykten, porträtt och pallbilder, och loggar händelser |
| `scripts/build_hemmet.py` | Bygger sidan, spritarna och renderar 3D-modellerna |
| `scripts/veckan.py` | Skriver underlaget till veckobrevet, `hallen.hemmet.wtf/veckan.txt`: de senaste 7 dagarna, bara fakta |
| `scripts/render_model.py` | Ritar en glTF-modell till en bild (ren numpy, inget GL) |
| `scripts/build_dist.py` | Samlar sidan i `dist/` för webbhotellet |
| `scripts/build_demo.py` | Bygger förhandsvisningen med påhittad historik i `DEMO/` |
| `scripts/hamta-frienship.bat` | Det Windows schemaläggare kör var 30:e minut (hämta + bygg) |
| `scripts/serve.py`, `lokal-server.bat` | Lokal server på port 5173 |
| `scripts/bnet_probe.py` | Testar vad Blizzards API svarar på |
| `data/hc/` | Frienships data: `members.json`, en snapshot per dag, `events.jsonl`, `state.json` |

Kräver `BNET_ID` och `BNET_SECRET` i `.env`, och Pillow + numpy (`pip install pillow numpy`) för byggsteget.

`hemmet/typo.html` och `hemmet/siffror.html` är testsidor från typsnittsvalet. De laddas inte upp och kan tas bort.

## Datan

**Historiken.** Varje körning skriver över dagens snapshot, så det blir en per kalenderdag. Tidslinjen
dyker upp när det finns två dagar. Börjar mätningen på releasedagen räknas första dagens levels från 1 (`FROM_START`);
annars är första snapshoten bara utgångsläge.

**Tidslinjen** följer händelserna: tavlan visar varje karaktärs level vid exakt tidpunkt (dingen som den hämtning
som såg den), och reglaget går i halvtimmar med klockslag. Utan dings faller den tillbaka på dagens ögonblicksbild.
Med `FROM_START` börjar tidslinjen vid releasen 00:00 med alla på level 1 i Elwynn. Levels som fanns redan i första snapshoten räknas som "före mätningen"
och ger varken kronor eller plats i Förstafemman.

**Händelser** (`events.jsonl`) får klockslag från körningen som upptäckte dem: `level`, `login`, `logout`,
`hk`, `rep` (ny faktion på Exalted), `epic` (första gången med en viss epic på sig) och `set` (första gången med ett komplett set, minst fem delar). Ju tätare körningar, desto exaktare. Första körningen för en ny
uppgift (t.ex. rykten) är bara utgångsläge och ger inga händelser.

**Det API:t inte har, och hur vi löser det:**

| Saknas i Classic-API:t | Lösning |
|---|---|
| Yrken | Finns inte. "Först till 300" ersattes av "Först till Exalted" (rykten finns) |
| Healing power | Summeras ur utrustningens "Equip: Increases healing done … by up to N". Enchants och setbonusar räknas inte |
| Utloggningstid | Märks när profilen ändras efter en inloggning. Passlängder är därför uppskattade (± en körning) |
| Beta/PTR | Inga betarealms i API:t. `dynamic-classic-beta` finns men är tom |

**Helkroppsbilder.** Blizzards `character-media` ger `main-raw` (1600×1200, genomskinlig). De hämtas bara för
topp tre per topplista, totalt och per klass (ca 60 st), förnyas efter 20 timmar och rensas när någon faller ur.
Bygget beskär dem med **samma skala räknat från fötterna** (`RENDER_REF`), så att en gnome inte blir lika lång som en night elf.

**Robusthet.** Alla anrop görs om upp till fyra gånger vid timeout eller avbrutet svar, även inloggningen.
En karaktär som inte svarar hoppas över i stället för att fälla körningen. Loggen ligger i `data/hc/hamtning.log`.

## Hall of Fame

`/hallen/` byggs av `scripts/hallen.py` ur `hemmet/hallen.template.html`, `hemmet/hallen3d.js` (figurerna) och `hemmet/hallen_rum.js` (rummen), vid varje hämtning efter `build_hemmet.py`.

- **Liggaren** `data/hemmet/hallen.json` minns varje förstaplats. Rader läggs till men tas aldrig bort.
  På sidan syns bara de som bor i guilden: flyttar någon ut går platsen till nästa, och tillbaka om de kommer hem igen.
  `--lista` skriver ut den, `--fran-git` räknar om den ur hela git-historiken.
- **Vem som var först:** karaktären ska ha bott i HEMMET när det hände, precis som i Förstafemman i Wrapped. Därför kan hallen skilja sig från Bedrifter.
- **Alts:** achievements gäller hela kontot. En karaktär räknas bara med eget bevis: skill, HKs, rykte eller boss-kills i statistiken inom 36 timmar.
  För zoner krävs en tid med sekunder, alts får bara hela minuten.
- **Levels:** bara 25, 45 och 60, där Blizzard har exakta tider. Level 10 räknas aldrig.
- **Achievements** (`TAGNA` och `ATT_TA` i mallen) samlar allt på ett ställe: förstaplatserna, våra egna mål (`MÅL`), exalted som ingen har (`EXALTED`) och det vi gör ihop (`GEMENSAMT`) i `hallen.py`.
  Målen mäts i spelstatistiken och har trappsteg: när ett är taget visas nästa. Ändra aldrig ett steg som finns, lägg till ett nytt sist. Tiden är när hämtningen såg det (`mål:` i `plats`, `gemensamt` i liggaren).
  De gemensamma stegen är satta ur takten 10-31 december 2026, så att det första tar ungefär tre månader. Bossarna räknas i personkills: 20 som fäller The Wild King ihop är 20.
  Umbrinoth saknas i Blizzards statistik och hämtas från racet på raidingsidan (`hämta_racet()`), som bara har varje teams första kill. Går det inte att nå gäller det senaste i liggaren.
  `sedda` i liggaren minns vad var och en hade klarat vid första mätningen, så den som flyttar in med allt klart tar inget. Ikonerna ligger i `data/forever/hallen-ikoner/`, hämtade ur spelets filer.
- **Character pane** (`panel()`) är samma i rummen och när man klickar på ett namn i listorna (`oppna()`, en dialog). Alla i guilden finns i `vitrin.json`, men liggaren sparar bara dem som står i hallen.
- **Bilderna** sparas i `data/hemmet/hallen/` när platsen tas. **Statyerna** ligger i `assets/hallen/` och laddas först när någon kliver in i ett rum. På datorn öppnas Levelingresan av sig själv, på mobilen väljer man.
  De packas lokalt med `prototyp/hallen/statyer/packa_hallen.py`. Den som saknar staty visas med bild.
- **Rummen** (Levelingresan, Raiding, Gear, Professions, PvP, Exploration) fylls av `RUMMEN` i mallen. Nya förstaplatser ställer sig själva på plats.
  Ljus, mark och möbler per rum står i `RUM` och `möblera()` i `hallen_rum.js`. Möblerna i `assets/hallen/mobler/` packas lokalt med `prototyp/hallen/statyer/packa_rum.py`.
  Alla står i ring runt HEMMETs emblem (`platser()`) och kameran åker sakta runt. Emblemet (`emblem()`, format ur `assets/hallen/sigill.svg`) är mörk sten där bara kanterna och sprickorna lyser, inte metall. Allt ljus följer `puls()`: emblemet, golvet, guldringen och lavan. Var nionde sekund slår det till med en dubbel duns (`duns()`), och ljusvågor går ut över scenen. Axlar och vapen har spelets egen storlek och vinkel per ras och kön (`skala` och `vrid` i `kroppar/*.json`, från `kropp.py`). Rummen ligger i mörker runt en rund scen, och möbler som hamnar mellan kameran och scenen löses upp (`undan()`). Kameran backar tills hela scenen får plats under rubriken (`hem()`).
  Klickar man på någon släcks rummet (`släck()`) och figuren står ensam med sin gear, sina siffror och förstaplatser (`inspekt()` i mallen). Underlaget är `vitrin` i `hallen.json`: den som flyttar ut behåller det sista. Föremålens text sparas i `items.json` när gearen hämtas, äldre föremål ligger i `data/forever/foremal.json` (`scripts/foremal_static.py`).
- **Levelingresan** visar bara den första i varje klass. De fem första till level 60 står i Racet till 60 och bland achievements. På mobilen laddas rummen först när man trycker på knappen (`#pall`).
- **Rummet och topplistorna** beter sig som två sidor: stannar man mitt emellan glider skrollen vidare (`glid()`).
- **Raiding** har en flik per raid, och bara guildens egna grupper räknas. Den som var där först med en pug står kvar i liggaren men visas inte.
  En ny raid läggs till sist i `RAIDS` och `RAIDNAMN` i `hallen.py`, och fliken dyker upp när guilden har klarat den.
- **Gear** visar den första epicen, det första hela setet, den första i varje dungeon-set (`dset:` i `plats`), Field Marshal-setet och så småningom legendaryn.
- **PvP** visar rankerna, den första Field Marshal i varje klass, PvP-ryktena och rekorden (`PVPREK`). Rekorden kan byta ägare och räknar hela karaktärens tid, även före HEMMET.
- **Topplistorna** under rummen (`TOPP` och `topplistor()` i `hallen.py`) har samma kategorier som rummen, utom Gear och plus Hemmaliv: den här veckan, förra veckan och genom tiderna.
  Veckan börjar natten till onsdag (midnatt UTC) och är skillnaden mellan två dagssnapshots. Den som kommer med mitt i veckan räknas från nästa.
  Den valda listan ritas som ett race (`spring()` i mallen, linjerna från Wrapped) där ansiktena följer med längst fram. En slumpad lista öppnas först (`slumpad()`). Kategori, lista och period väljs ovanför racet, och `hojd()` ger racet den höjd som är kvar, så att allt ryms på en skärm.
  Massmördaren räknar kills som ger XP (`med_xp()`: Blizzards rad för XP eller honor, minus honorable kills). Honor ligger i Krigsherren under PvP. Den prickade linjen är förra veckans etta.
- **Skylten:** `skylt()` skriver `hallen/skylt.json` till förstasidan på hemmet.wtf, som hämtar siffrorna härifrån. Raidgrupperna kommer från raiding-sidan (`hämta_raidgrupper()`). Bara antal, aldrig namn.
- **Parses:** `scripts/parses.py` hämtar guildens raidloggar från Warcraft Logs till `parses.json`, en rad per logg med antal och utan namn. Bara nya loggar hämtas, gamla räknas om en gång i veckan. Kräver `WCL_ID` och `WCL_SECRET` (nyckeln måste vara insläppt på Forever). Poängen delas med racet på raiding-sidan, därför stannar skriptet vid `POÄNGTAK`.
- **Priests som dör två gånger:** med Spirit of Redemption räknar Blizzard varje död dubbelt, så ökningarna blir jämna tal. `änglar()` halverar dödsfallen i dungeons, raids och battlegrounds de dagarna.
  Hämtningen sparar talangen som `sor` i `members.json`, och liggaren minns vilka som har haft den. Gäller bara Hall of Fame, inte veckobrevet, Bedrifter eller Wrapped.
- **Utseendet** kommer från Blizzards API. Den som har gömt hjälmen i spelet bär föremålet 134110 och står barhuvad här med. Guildens tabard får alltid HEMMETs vapen, eftersom API:ets `guild_crest` ofta är skräp.
- Går hallen inte att bygga sparas datan ändå, men sidan publiceras inte och den förra ligger kvar.

### Resan fryses vid nyår

När Wrapped har låst 2026 bygger `fryst_resa()` i `build_hemmet.py` startsidan av den låsta datan, historiken fram till årsskiftet och ikonerna i `data/hemmet/resan-2026/`.
Den läser bara från `wrapped-2026/`. Adressen är densamma, så gamla länkar fungerar. Bedrifter fortsätter uppdateras.

## HEMMET 2026 Wrapped

`/wrapped/` byggs av `scripts/wrapped.py` (från `build_hemmet.py`) ur `hemmet/wrapped.template.html`. Bakgrunderna ligger i `assets/raw/wrapped/`, se README där.
Siffrorna följer med vid varje hämtning till nyår och låses sedan i `data/hemmet/wrapped-2026/`: första körningen 2027 sparar årets sista medlemmar och
ögonblicksbild innan den hämtar (`wrapped.py --frys`), och bygget sparar resultatet med porträtt och helkroppsbilder. Efter det räknas inget om.
Mallen och bakgrunderna går fortfarande att ändra. Ta aldrig bort mappen: den går inte att räkna fram igen.

## Formspråket

Reglerna nedan är bestämda efter mycket provande. Följ dem hellre än att hitta på nya.

### Typsnitt: tre röster, samma logik som Blizzards Forever-sida

| Typsnitt | Variabel | Används till |
|---|---|---|
| **Cinzel** | `--font-display` | Loggan och rubriker (alltid versaler) |
| **Marcellus** | `--font-ui`, `--font-label` | Det som i spelet står i Friz Quadrata: små rubriker ovanför sektioner, etiketter, knappar, namn, sloganen |
| **Open Sans** | `--font-body`, `--font-num` | Allt man läser, menyn, statusraden och **alla siffror** |

- Marcellus har bara en vikt. Falsk fetstil är avstängd (`font-synthesis: none`); det som ska vara fetare får en tunn
  kontur i samma färg (`-webkit-text-stroke`). Hierarki görs med storlek och färg.
- Siffror står aldrig i Marcellus: dess nolla ser ut som ett O. En siffra inne i en Marcellus-etikett ("på level 60", "Resan till 60") sätts med `NUM()` i app.js, som ger klassen `.n` (Open Sans).
- Storlekar för gränssnittstext: 12 · 14 · 15 · 17 · 20 px. Versaletiketter har spärrningen `--cap`.

### Färger: varje färg har en roll

| Färg | Betyder | Exempel |
|---|---|---|
| **Blått** | Det man gör | Knappar, valda flikar och filter i loggans färger: turkosblå (`--act-500/600`) med sandfärgad ram (`--act-rim`) och krämvit text (`--act-ink`), sedan 2026-10-17 (marinblå + guld kändes fult). Klarblått bara som ljus (skenet under pallen, meeting stone) |
| **Guld** | Det man uppnår | Rubrikernas slutord, små rubriker, kronor, klara achievements, din egen rad, "NY"-taggar |
| Klassfärger | Vem | Bara på namn och porträttramar |
| Kvalitetsfärger (blå/lila/orange) | Rang | Bara på pallen och kronkorten |
| Grönt | — | Används inte (undantag: healer-ikonen och "lever"-pricken vid Uppdaterad) |

Rubriker har sin bärande del i guld: `<h2 class="d1">Guildens <span>highscore</span></h2>`.

### Pergamentet betyder "resultat och utmärkelser"

Achievement-bakgrunden används där något uppnås eller avgörs: achievements, kronkorten (level 40/50/60),
utmärkelsekorten i statistiken, highscore-listan, jämförelsebladet, nyckeltalen och Förstafemman. Guldpergament = taget, mörkt = inte avgjort än.
Diagrammen ligger på mörkt pergament med guldkurvor (toppunkten benvit med guldring). Gruppsöket har sin egen stil: spelets Group Finder-fönster
(panelen med äventyrarna och spelets rollikoner).

### Spelets egen grafik

| Var | Grafik | Källa |
|---|---|---|
| Achievements, kronkort | Ram, pergament, sköld, level- och rangikoner | `assets/raw/interface/achievementframe`, `icons` |
| Topplistornas rubrik | Föremålsikoner (bröstplåt, svärd, trollstav, talisman, sköld) | `assets/raw/interface/icons/*.jpg` |
| Pallen | Helkroppsbilder på lådor, Alliance-bannern bakom ettan | API:t · `assets/raw/world/crate`, `banner` |
| Gruppsöket | Dungeon Finder-ögat (80 rutor, animerat), meeting stone som bakgrund | `assets/raw/interface/hud` · `assets/raw/world/meetingstone` |
| Flytta in | En lägereld under kanten: sken och gnistor (canvas) | egen |

3D-modellerna (sten, banner, låda) renderas en gång av bygget till `hemmet/ach/*.webp`. Ta bort filen för att rendera om.

### Texterna

Sidan pratar med guilden, inte om sig själv. Inga funktionsbeskrivningar ("du kan spola i tiden",
"tomma platser visar…") och ingen teknik i sektionerna: den står i FAQ:n under "Var kommer siffrorna på sidan ifrån?".
Förklaringar som ändå behövs läggs som ?-knapp med tooltip (`.help`). Tonen är varm, "vi", med glimt i ögat:
"Vem är guildens Jokerd?", "– Mamma, kan vi köra Deadmines? – Vi har Deadmines hemma."

## Förhandsvisningen (DEMO)

En fristående demo med påhittad historik, för guildledningen och för rekrytering ("det här vill jag vara en del av").

```bash
python scripts/fetch_hemmet.py --realm spineshatter --guild "gli tch" --out data/demo-bas   # en gång
python scripts/build_demo.py                                                                 # → DEMO/
```

- **Karaktärerna** är GLI TCH:s riktiga (namn, klass, porträtt, helfigurer, utrustning), hämtade till `data/demo-bas/`.
- **Historiken** är påhittad och seedad (samma varje gång): alla börjar på level 1 den 5 november och levlar till 24 december.
  Hämtningen simuleras: var 30:e minut till 1 december (racet), sedan varje timme; dings får hämtningens tidpunkt.
  Sidan är fylld överallt: minst en tank, healer och dps per dungeon i slutet, och nya medlemmar under julveckan.
  Levels per dag, dings med klockslag, spelpass, kills och Exalted skrivs till `data/demo/` i samma format som den riktiga hämtningen.
  Takten styrs av `HOURS` (speltimmar till 60) i `build_demo.py`; nuläget (item level, HP …) räknas om från TBC-siffror till level 60.
- **Sidan** är samma mall och `app.js`, byggd med `--demo`: "nu" fryses vid 24 dec 21:30 (`DATA.demo.now`), texterna byts till
  "vad som kommer"-form ("Följ resan till 60" …) med ett extra stycke och knapparna FAQ och Flytta in, och en märkning
  "Förhandsvisning · exempeldata" ligger i hörnet. Nedräkningen i heron är fortfarande riktig.
- **`DEMO/`** är fristående (egna spritar, `demo-renders/`, `ach/`, `zones/`): ladda upp hela mappen via FTP.
  Den riktiga sidan, `data/hc` och schemaläggningen rörs inte. Förhandsgranska lokalt på http://localhost:5173/demo.html.

Texterna för demon sätts i `app.js` (`if (DEMO_MODE) { … }`).

**Rekryteringssidan (`DEMO_LIVE/`)** byggs i samma körning (`--demo --recruit`): bara heron, "A Guild of Guilds", FAQ och
Flytta in syns. "Se vad som väntar" (hero och meny) öppnar demons sektioner i en overlay ovanpå sidan (`#showcase`),
med "Stäng" och Esc. FAQ- och Flytta in-knapparna inne i overlayen stänger den och scrollar dit. Publiceras med `python scripts/publicera_prerelease.py`: bygger, kopierar till repot
`hemmet_prerelease` (utcheckat bredvid projektet) och pushar; dess Pages-flöde lägger ut den på
https://hemmet.wtf (domänen på GoDaddy pekar dit). Remsan under heron visar Discords medlemmar och online (live).

**Pilarna** (den handritade pilen i `assets/raw/interface/arrow.png`, färgad guld av bygget): en per sida och de pekar på
det man ska prova. På rekryteringssidan mot "Se vad som väntar", i demon mot spelknappen ("Tryck här och se guilden levla!",
försvinner när man tryckt).

## När HEMMET finns i spelet

Byt realm, guild och utmapp i `scripts/hamta-frienship.bat`:

```bat
python scripts\fetch_hemmet.py --realm <realm> --guild "HEMMET" --out data/hemmet
python scripts\build_hemmet.py --src data/hemmet
```

`fetch_hemmet.py` provar namnrymderna `classicann`, `classic1x` och `classic` och väljer den där guilden finns.
Hamnar Forever i en ny namnrymd läggs den till i listan i `configure()`.

## Publicering

**GitHub Actions** (`.github/workflows/hamta.yml`) kör hämtning och bygge var 30:e minut (startas av cron-job.org via GitHubs API, och via "Run workflow"),
committar datan (`members`, `items`, `state`, `events`, `snapshots`) tillbaka till repot och publicerar `dist/`
på **GitHub Pages**: https://hallen.hemmet.wtf . Porträtt, ikoner och helkroppsbilder
ligger i Actions-cachen, inte i repot. Boten committar var 30:e minut: kör `git pull` innan du ändrar lokalt.

Secrets (Settings → Secrets and variables → Actions): `BNET_ID`, `BNET_SECRET`.
Pages: Settings → Pages → Source: GitHub Actions. Egen domän: skriv in den under Settings → Pages → Custom domain
och lägg hos domänleverantören en CNAME för `www` → `fredrik-holmlund.github.io` samt GitHubs A-poster för domänen utan www.
Realm och guild sätts som Variables i repot (`REALM`, `GUILD`, `OUT`, ev. `NS`): utan dem körs Frienship. När HEMMET finns: `OUT=data/hemmet`.
**API-vakten** (`.github/workflows/vakt.yml`, `scripts/api_vakt.py`) provar varje morgon gissade Forever-namnrymder
och larmar på varje ändrat svar (403 = okänd, 404 = finns men tom, 200 = lever) och nya realmer, jämfört med `data/api-vakt.json`. Vid fynd skapas ett issue (etikett `api-vakt`) som ger ett mejl.
Stäng issuet när fyndet är omhändertaget; spara ny jämförelse med `python scripts/api_vakt.py --spara-bas`.
Lokalt fungerar allt som förut med `.env`; Windows-schemat är avstängt.
