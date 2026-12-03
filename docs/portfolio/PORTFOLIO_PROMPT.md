# Úkol: Rozprava jako hlavní projekt portfolia

Pracuješ v repozitáři mého osobního portfolia (Next.js, dvojjazyčný web CZ/EN).
Přidej do něj projekt **Rozprava** jako jeho hlavní projekt. O Rozpravě víš jen to,
co je v tomto promptu. Fakta ber výhradně z části „Fakta“; nic nedopočítávej,
nezaokrouhluj a nepřidávej.

Postup:

1. Nejdřív projdi portfolio: router a i18n (jak se řeší CZ/EN a URL jazyků),
   kde jsou data projektů, existující komponenty, design tokeny, typografii,
   číslovanou navigaci a jak se dnes používá `next/image`.
2. Krátce mi popiš plán (kam umístíš sekci na úvodní stránce, jak bude vypadat
   stránka případové studie, které komponenty použiješ nebo rozšíříš) a pak ho
   proveď. Pokud něco z tohoto promptu nejde udělat bez porušení stávajícího
   designu, napiš proč a navrhni nejbližší řešení.
3. Na konci spusť lint, typecheck a build portfolia, ukaž mi diff a seznam
   změněných souborů. **Necommituj ani nepushuj**; počkej, až změny zkontroluji.

---

## 1. Cíl

Rozprava je středobod portfolia. Musí mít **jiné, výraznější místo než všechny
ostatní projekty**, ne další dlaždici v gridu:

- **Úvodní stránka:** samostatná sekce přes celou šířku hned pod hero, s vlastním
  layoutem (například text a klíčová fakta vlevo, velký screenshot výsledků
  vpravo, pod tím menší mobilní screenshot). Ostatní projekty zůstávají v gridu
  pod ní. Pokud je Rozprava už v gridu, v gridu ji nezdvojuj.
- **Případová studie:** samostatná stránka `/work/rozprava` a její anglická
  verze podle toho, jak portfolio řeší jazykové verze URL.
- Konkrétní layout navrhni podle stávajícího designu portfolia.

## 2. Stav projektu

- Na teaseru i na stránce případové studie viditelně ukaž štítek
  **„Ve vývoji“ / „In development“**. Štítek musí být textový, ne jen barva.
- Jasně odděl **hotové** od **plánovaného**. Plánované věci patří do sekce
  „Plán / Roadmap“ a nikde nesmí působit jako hotový výsledek (žádné
  tvrzení o provedených experimentech ani „výsledky benchmarku“). Rozsah
  anotace a škálu relevance uváděj jako plánované parametry.

## 3. Fakta (jediný zdroj pravdy)

Všechno níže je ověřené z repozitáře Rozpravy nebo od autora. Data jsou
stav k uvedenému dni; když číslo použiješ, nech u něj datum nebo kontext.

### Rozprava: co to je

- Webová aplikace pro vyhledávání v tom, co poslanci skutečně řekli
  v Poslanecké sněmovně ČR. „Rozprava“ je pracovní název.
- Zdroj: stenozáznamy Poslanecké sněmovny z psp.cz a otevřená data Sněmovny
  (poslanci, schůze, body jednání, hlasování).
- Rozsah: 9. a 10. volební období, tedy od listopadu 2021. Import v listopadu
  2026 evidoval 18 500 očekávaných stran přepisu (13 926 + 4 574).
- Rozhraní je v češtině. Vývoj začal v listopadu 2026; projekt je ve vývoji.
- Má veřejné nasazení (Cloudflare + Neon, 28. 11. 2026). Odkazy v portfoliu
  zapni až po potvrzení autorem (viz „Odkazy“).

### Co aplikace umí (hotovo)

- **Hledání ve všech tvarech slova.** Dotaz „důchod“ najde i „důchodu“
  a „důchody“; uvozovky hledají přesný tvar nebo frázi, OR spojuje alternativy,
  minus slovo vylučuje. Příklad z 26. 11. 2026: „důchod“ našel 2 613 projevů,
  samotný přesný tvar 867. Tvary určuje při importu nástroj MorphoDiTa
  (model MorfFlex CZ).
- **Česká výplňová slova** („jak“, „se“, „na“…) se z delších dotazů
  vynechávají. Když všechna slova obsahuje méně než 100 projevů, ukážou se
  i projevy, kterým jedno slovo chybí; úplné shody jsou první.
- **Hledání podle významu.** K výsledkům se slovy dotazu přidá projevy
  s podobným významem, i když hledaná slova neobsahují, a označí je
  „Podobný význam“. Projevy (40 a více slov, bez procedurálních poznámek
  předsedajícího) jsou rozdělené na pasáže kolem 250 slov, převedené na
  vektory modelem Voyage `voyage-4-large` a uložené v pgvectoru s indexem HNSW.
  Stav 26. 11. 2026: 76 965 pasáží z 38 021 projevů. Pořadí výsledků spojuje
  fulltext a význam metodou reciprocal rank fusion (RRF).
- **Filtry a řazení:** volební období, řečník, poslanecký klub, bod/tisk,
  datum; řazení podle relevance nebo data.
- **Doslovné citace.** Každý výsledek je doslovný úryvek přepisu se
  zvýrazněnými slovy, s odkazem na konkrétní odstavec a na originál na psp.cz.
  Neautorizované přepisy jsou označené.
- **Shrnutí s citacemi.** Nad prvními osmi výsledky vznikne krátké shrnutí
  (Claude API, model Claude Haiku 5.5, se zapnutými citacemi). Kód potom
  každou větu kontroluje: věta bez citace se zahodí, stejně jako věta, jejíž
  text v uvozovkách není doslova v citovaném odstavci. Když v nalezených
  projevech nic relevantního není, aplikace to řekne a nic si nedomýšlí.
  Shrnutí se ukládají do mezipaměti a útrata má pevný měsíční limit 5 USD.
- **Čtečka přepisu** s kotvami na odstavce, přehledem řečníků na stránce
  a mapou celého jednacího dne.
- **Karta citace:** obrázek PNG s doslovnou citací, jménem, datem, schůzí
  a stranou přepisu. Vybrat jde jen úsek citace, upravit text nejde. Odkaz na
  kartu drží konkrétní uloženou verzi přepisu.
- **Profily poslanců** (aktivita, účast na hlasování) a **archiv schůzí**.

### Jak to funguje (pipeline)

1. **Import z psp.cz.** Jediná část systému, která psp.cz kontaktuje.
   Stahuje stránky stenozáznamů (jeden požadavek za sekundu, lze navázat po
   přerušení) a otevřená data Sněmovny. Projevy rozdělené mezi stránky skládá
   dohromady, přiřazuje řečníky a ukládá verze přepisu včetně stavu
   autorizace; pozdější opravy staré verze nepřepisují. První úplné stažení
   archivu trvalo asi 23 hodin.
2. **PostgreSQL** drží projevy, odstavce, verze, tvary slov, pasáže
   s vektory a hlasování. Webové požadavky čtou jen databázi, nikdy psp.cz.
3. **Tvary slov:** MorphoDiTa označkuje každý nový projev při importu.
4. **Embeddingy:** Voyage, vektory v pgvectoru (HNSW).
5. **Vyhledávání:** fulltext ve všech tvarech + nejbližší pasáže podle
   významu, spojené přes RRF.
6. **Shrnutí:** Claude API s citacemi, kontrola každé věty v kódu, mezipaměť,
   měsíční limit útraty. Všechna volání placených API jdou přes jeden modul.
7. **Provoz:** FastAPI aplikace v kontejneru na Cloudflare Containers za
   Workerem, databáze Neon Postgres ve Frankfurtu, cron nastavený pro denní
   import a limity požadavků na návštěvníka u shrnutí a vyhledávání.

Diagram pipeline klidně nakresli (HTML/CSS nebo SVG v rámci stávajícího
designu): `psp.cz → import → PostgreSQL → tvary slov + embeddingy →
vyhledávání (fulltext + význam, RRF) → výsledky s citacemi → shrnutí s citacemi`.

### Zásady, podle kterých je Rozprava postavená

- Citace jsou doslovné; zkracuje se jen výpustkou „…“, nic se nepřeformulovává.
- Žádné tvrzení bez zdroje: každá věta shrnutí cituje uložený projev.
- Text od AI nikdy nevypadá jako citace (shrnutí je bezpatkovým písmem
  v panelu odpovědi, citace patkovým písmem v kartách).
- Nestrannost: všechny strany mají zatím stejnou neutrální šedou značku;
  výsledky se řadí jen podle relevance nebo data.

### Stack

Python, FastAPI, Jinja2 (stránky renderované na serveru), čistý JavaScript,
čisté CSS s design tokeny, PostgreSQL 18, pgvector, SQLAlchemy 2, Alembic,
MorphoDiTa, Voyage AI (embeddingy), Claude API (citace), Cloudflare Containers
a Workers, Neon, uv, pytest, Ruff, Pyright.

### Výzkum: StenoBench (pracovní název), ve vývoji

Rozprava je teď základem výzkumného projektu StenoBench: benchmarku pro
vyhledávání v českých parlamentních přepisech.

**Hotovo:**

- Export 94 985 projevů z databáze Rozpravy (9. a 10. volební období,
  8. 11. 2021 – 27. 11. 2026) s metadaty: období, schůze, tisk, mluvčí,
  ID osoby z psp.cz a stav autorizace přepisu; k exportu patří otisky SHA-256
  a metadata exportu.
- Validace proti korpusu ParlaMint-CZ 5.0: na 158 společných jednacích dnech
  je medián poměru počtu projevů na den 0,98 a žádný den z ParlaMintu nechybí.
  Rozdíly vysvětluje odlišné dělení projevů a mezery v ParlaMintu u nočních
  a pokračujících schůzí.
- Uzávěrka korpusu: 13. 11. 2026 (neúplná 37. schůze 10. období vyřazena).
  Datum uzávěrky patří ke korpusu. Rozsah až do 27. 11. 2026 patří
  k celému exportu.

**Plánováno (roadmapa, nic z toho zatím není hotové):**

- Ručně anotovaná sada zhruba 120 dotazů několika typů, relevance na škále
  0–2, druhý anotátor a měření shody (Cohenova kappa).
- Srovnání metod: BM25 s českou lematizací i bez ní, embeddingy Voyage,
  open-source modely (bge-m3, multilingual-e5), hybrid (RRF), rerankery
  a model doladěný na sněmovních datech.
- Zveřejnění datasetu na Hugging Face a technický report v angličtině.
- Nasazení nejlepší konfigurace zpět do Rozpravy.

### Odkazy (zástupné hodnoty)

Dej je do jednoho konfiguračního místa (např. k datům projektu):

```ts
const ROZPRAVA_LIVE_URL = ""; // TODO: doplní autor
const ROZPRAVA_REPO_URL = ""; // TODO: doplní autor
```

Prázdný odkaz se nevykreslí (žádné `href="#"`, žádné „brzy“). Externí odkazy
otevírej s `rel="noopener noreferrer"` a s viditelnou ikonou nebo textem, že
vedou ven.

Pro autora: ověřené adresy jsou `https://rozprava.vojtech-balcar.workers.dev/`
a `https://github.com/vojtechbalcar/rozprava` (veřejný repozitář). Hodnoty
v konfiguraci ponech jako zástupné, dokud autor nepotvrdí jejich zveřejnění
v portfoliu.

## 4. Obsah případové studie

Pořadí sekcí (čísluj je, pokud to odpovídá číslované navigaci portfolia):

1. Hlavička: název, podtitul, štítek „Ve vývoji“, krátký řádek metadat
   (rok 2026, typ projektu: webová aplikace a výzkum, stack ve zkratce),
   odkazy, velký screenshot.
2. Problém
3. Co Rozprava dělá
4. Jak funguje (pipeline, ideálně s diagramem)
5. Zásady
6. Výzkum: StenoBench (Hotovo / Plán)
7. Stack
8. Galerie screenshotů (desktop a mobil)
9. Odkazy

Nevymýšlej roli, tým, časovou osu, metriky návštěvnosti, citace uživatelů
ani výsledky benchmarku.

## 5. Hotové texty

Texty můžeš zkracovat, aby se vešly do layoutu, ale nepřidávej fakta ani
přívlastky. V češtině dodrž typografii: nezlomitelná mezera za jednopísmennými
předložkami a spojkami (v, s, k, z, o, u, a, i), mezi skupinami číslic
(94 985) a v datech (13. 11. 2026); české uvozovky „…“, desetinná čárka (0,98),
pomlčka s mezerami v rozsazích dat. V angličtině čárka jako oddělovač tisíců
(94,985) a desetinná tečka (0.98).

### Teaser na úvodní stránku

**CZ**

> Štítek: Hlavní projekt · Ve vývoji
>
> **Rozprava**
>
> Vyhledávání v tom, co poslanci skutečně řekli ve Sněmovně.
>
> Rozprava spojuje stenozáznamy Poslanecké sněmovny od listopadu 2021 do
> jednoho prohledávatelného archivu. Najde slovo ve všech jeho tvarech
> i projevy s podobným významem. Každý výsledek je doslovná citace s odkazem
> na přepis a každá věta krátkého shrnutí cituje projev, ze kterého vychází.
> Na Rozpravě teď vzniká StenoBench, benchmark pro vyhledávání v českých
> parlamentních přepisech.
>
> Fakta: 9. a 10. volební období · 94 985 projevů v exportu · ověřeno proti
> ParlaMint-CZ 5.0
>
> Odkazy: Případová studie → · Živá aplikace ↗ (jen když je URL vyplněná)

**EN**

> Label: Featured project · In development
>
> **Rozprava**
>
> Search what Czech MPs actually said in parliament.
>
> Rozprava brings the Czech Chamber of Deputies' stenographic transcripts
> since November 2021 into one searchable archive. It finds a word in all its
> inflected forms, as well as speeches with a similar meaning. Every result
> is a verbatim quote linked to the transcript, and every sentence of a short
> summary cites the speech it comes from. Rozprava is now the basis of
> StenoBench, a retrieval benchmark for Czech parliamentary transcripts.
>
> Facts: 9th and 10th terms · 94,985 speeches exported · validated against
> ParlaMint-CZ 5.0
>
> Links: Case study → · Live app ↗ (only when the URL is set)

### Případová studie (CZ)

**Rozprava**
Vyhledávání v tom, co poslanci skutečně řekli ve Sněmovně.
Štítek: Ve vývoji

**Problém**
Stenozáznamy Poslanecké sněmovny jsou veřejné a dělí se podle schůzí
a jednacích dnů. Import v listopadu 2026 evidoval 18 500 očekávaných stran
za 9. a 10. volební období. Projev může pokračovat na další stránce a přepis
se může před autorizací změnit. Dohledat, co kdo k určitému tématu řekl
napříč roky a schůzemi, je proto pracné.

**Co Rozprava dělá**
Rozprava stahuje stenozáznamy 9. a 10. volebního období do jedné databáze
a dělá z nich prohledávatelný archiv. Slovo najde ve všech tvarech: dotaz
„důchod“ najde i „důchodu“ a „důchody“. K výsledkům přidá i projevy
s podobným významem a zřetelně je označí. Výsledky jde filtrovat podle
období, řečníka, klubu, bodu jednání a data.

Každý výsledek je doslovný úryvek s odkazem na konkrétní odstavec přepisu
a na originál na psp.cz. Nad prvními výsledky vznikne krátké shrnutí, ve
kterém každá věta cituje projev, ze kterého vychází. Z libovolného úseku
projevu jde udělat kartu citace: obrázek s doslovným textem a jeho původem.

**Jak funguje**
Import je jediná část, která komunikuje s psp.cz. Stahuje stránky přepisů
a otevřená data Sněmovny, skládá projevy rozdělené mezi stránky, přiřazuje
řečníky a ukládá verze přepisu včetně stavu autorizace. Při importu nástroj
MorphoDiTa určí tvary slov a projevy se rozdělí na pasáže, které model Voyage
převede na vektory uložené v PostgreSQL s rozšířením pgvector.

Vyhledávání spojuje fulltext ve všech tvarech slov s hledáním podle významu
(reciprocal rank fusion). Shrnutí píše Claude API se zapnutými citacemi; kód
pak každou větu ověří a větu bez citace, nebo s citací, která není doslovná,
zahodí. Placená API jdou přes jeden modul s mezipamětí a měsíčním limitem
útraty. Aplikace běží na Cloudflare Containers s databází Neon. Import
nových přepisů je naplánovaný denně.

**Zásady**
Citace jsou doslovné a zkracují se jen výpustkou. Žádné tvrzení bez zdroje.
Text od AI nikdy nevypadá jako citace. Strany mají stejně výrazné značky
a výsledky se řadí jen podle relevance nebo data.

**Výzkum: StenoBench**
Rozprava je teď základem výzkumného projektu StenoBench (pracovní název),
benchmarku pro vyhledávání v českých parlamentních přepisech. Projekt je ve
vývoji.

*Hotovo*
- Export 94 985 projevů z 9. a 10. volebního období (8. 11. 2021 –
  27. 11. 2026) s metadaty o období, schůzi, tisku, mluvčím, ID osoby
  z psp.cz a stavu autorizace, s otisky SHA-256.
- Validace proti korpusu ParlaMint-CZ 5.0: na 158 společných jednacích dnech
  je medián poměru počtu projevů na den 0,98 a žádný den z ParlaMintu
  nechybí. Rozdíly vysvětluje odlišné dělení projevů a mezery v ParlaMintu
  u nočních a pokračujících schůzí.
- Uzávěrka korpusu 13. 11. 2026; neúplná 37. schůze 10. období je vyřazena.

*Plán*
- Ručně anotovaná sada zhruba 120 dotazů několika typů s relevancí 0–2,
  druhým anotátorem a měřením shody (Cohenova kappa).
- Srovnání BM25 (s českou lematizací i bez ní), embeddingů Voyage,
  open-source modelů (bge-m3, multilingual-e5), hybridního hledání (RRF),
  rerankerů a modelu doladěného na sněmovních datech.
- Dataset na Hugging Face a technický report v angličtině.
- Nasazení nejlepší konfigurace zpět do Rozpravy.

**Stack**
Python, FastAPI, Jinja2, čistý JavaScript a CSS, PostgreSQL 18, pgvector,
SQLAlchemy, Alembic, MorphoDiTa, Voyage AI, Claude API, Cloudflare Containers,
Neon.

### Case study (EN)

**Rozprava**
Search what Czech MPs actually said in parliament.
Label: In development

**The problem**
The Czech Chamber of Deputies publishes its stenographic transcripts by
sitting and day. In November 2026, the importer recorded 18,500 expected
pages for the 9th and 10th terms. A speech can continue on the next page,
and the transcript can change before it is authorised. Finding what someone
said about a topic across years and sittings takes time.

**What Rozprava does**
Rozprava imports the transcripts of the 9th and 10th terms into one database
and turns them into a searchable archive. It finds a word in all its Czech
inflected forms: a search for “důchod” (pension) also finds “důchodu” and
“důchody”. It adds speeches with a similar meaning and labels them clearly.
Results can be filtered by term, speaker, parliamentary group, agenda item
and date.

Every result is a verbatim excerpt linked to its paragraph in the transcript
and to the original on psp.cz. A short summary of the top results cites, in
every sentence, the speech it is based on. Any passage of a speech can be
turned into a quote card: an image with the verbatim text and its source.

**How it works**
The importer is the only part that talks to psp.cz. It downloads transcript
pages and the Chamber's open data, joins speeches split across pages,
attributes speakers and stores every transcript version with its
authorisation status. During import, the MorphoDiTa tagger determines word
forms, and speeches are split into passages that a Voyage model turns into
vectors stored in PostgreSQL with pgvector.

Search combines full-text matching across word forms with meaning-based
retrieval (reciprocal rank fusion). Summaries are written by the Claude API
with citations enabled; the code then checks every sentence and drops any
sentence without a citation or with a quotation that is not verbatim. All
paid API calls go through one module with a cache and a monthly spending
limit. The app runs on Cloudflare Containers with a Neon database. The
import of new transcripts is scheduled daily.

**Principles**
Quotes are verbatim and shortened only with an ellipsis. No claim without a
source. AI-written text never looks like a quote. Parties are marked with
equally weighted labels, and results are ranked only by relevance or date.

**Research: StenoBench**
Rozprava is now the basis of StenoBench (working title), a retrieval
benchmark for Czech parliamentary transcripts. The project is in development.

*Done*
- An export of 94,985 speeches from the 9th and 10th terms (8 Nov 2021 –
  27 Nov 2026) with metadata on term, sitting, parliamentary print, speaker,
  psp.cz person ID and authorisation status, with SHA-256 checksums.
- Validation against the ParlaMint-CZ 5.0 corpus: on 158 shared sitting days
  the median ratio of speeches per day is 0.98, and no ParlaMint day is
  missing. The differences come from different speech segmentation and from
  gaps in ParlaMint for night and continued sittings.
- Corpus cut-off on 13 Nov 2026; the incomplete 37th sitting of the 10th term
  is excluded.

*Roadmap*
- A hand-annotated set of about 120 queries of several types, graded 0–2,
  with a second annotator and inter-annotator agreement (Cohen's kappa).
- A comparison of BM25 (with and without Czech lemmatisation), Voyage
  embeddings, open-source models (bge-m3, multilingual-e5), hybrid retrieval
  (RRF), rerankers and a model fine-tuned on Chamber data.
- The dataset on Hugging Face and a technical report in English.
- Deploying the best configuration back into Rozprava.

**Stack**
Python, FastAPI, Jinja2, plain JavaScript and CSS, PostgreSQL 18, pgvector,
SQLAlchemy, Alembic, MorphoDiTa, Voyage AI, Claude API, Cloudflare Containers,
Neon.

## 6. Design

Drž se stávajícího designového systému portfolia a nic nového nezaváděj:

- bauhausovský styl, off-white pozadí, černá, červená, hořčicová a modrá
  ze stávajících tokenů; výrazná bezpatková typografie; číslované navigační
  položky;
- žádné nové barvy, fonty, stíny, gradienty ani knihovny; použij existující
  komponenty a tokeny, a když něco chybí, rozšiř existující komponentu;
- vizuální identita Rozpravy (papírový podklad, žlutá zvýraznění, její fonty)
  se objevuje jen uvnitř screenshotů, do portfolia ji nepřebírej;
- „Hotovo“ a „Plán“ odliš strukturou a textem (nadpisy, štítky), ne jen
  barvou;
- rozlišení hotového a plánovaného musí být čitelné i na mobilu.

## 7. Screenshoty

Zdroj: `/Users/vojtechbalcar/Desktop/rozprava/docs/portfolio/screenshots/`.
Zkopíruj je do `public/projects/rozprava/` (názvy ponech) a vykresluj přes
`next/image` se zadanou šířkou a výškou a s rozumným `sizes`. Pokud složka
neexistuje, zeptej se mě, nehledej náhradu.

- Desktopové: 2880 × 1800 px (okno 1440 × 900 při 2×).
- Mobilní: 1170 × 2532 px (okno 390 × 844 při 3×).
- Série sleduje dotaz „novela stavebního zákona“. Světlé varianty jsou
  výchozí. Tmavé (`-dark`) použij jen tehdy, když portfolio má tmavý režim
  (přepínej je stejným mechanismem jako zbytek webu), nebo nanejvýš jako
  jednu dvojici světlý/tmavý v galerii.
- Screenshoty pocházejí z lokální instance bez klíčů Voyage a Claude API,
  nad archivem bez vektorového indexu. Výsledky zachycují fulltextové hledání
  podle českých tvarů slov. Sémantické hledání a shrnutí popiš v případové
  studii jako funkce aplikace, které tato série nezachycuje.
- Nepřidávej do popisků čísla, která jsou vidět na screenshotech (počty
  výsledků apod.); odpovídají stavu lokálního archivu, ne živé aplikaci.

| Soubor | Co ukazuje | Alt (CZ) | Alt (EN) |
| --- | --- | --- | --- |
| `search-desktop.png`, `search-desktop-dark.png` | Úvodní stránka: nadpis, vyhledávací pole s dotazem, filtry, přehled posledního načteného jednacího dne s čísly z teček | Úvodní stránka Rozpravy s nadpisem „Co ve Sněmovně opravdu zaznělo“ a vyhledávacím polem s dotazem „novela stavebního zákona“ | Rozprava home page with the headline “What was actually said in the Chamber” and a search box containing the query “novela stavebního zákona” (building act amendment) |
| `search-mobile.png`, `search-mobile-dark.png` | Totéž na mobilu | Úvodní stránka Rozpravy na mobilu s vyhledávacím polem a filtry | Rozprava home page on a phone with the search box and filters |
| `results-desktop.png`, `results-desktop-dark.png` | Výsledky: doslovné úryvky se zvýrazněnými slovy, štítek klubu, bod jednání, odkazy „Vytvořit kartu“ a „Otevřít v přepisu“, přehled hledaných tvarů slova; vpravo řazení a počty podle klubů a řečníků | Výsledky hledání „novela stavebního zákona“: doslovné úryvky projevů se zvýrazněnými slovy a odkazy do přepisu, vpravo počty projevů podle klubů a řečníků | Search results for “novela stavebního zákona”: verbatim speech excerpts with highlighted words and links to the transcript, with counts by parliamentary group and speaker on the right |
| `results-mobile.png`, `results-mobile-dark.png` | Výsledky na mobilu, filtry pod tlačítkem „Filtry“ | Výsledky hledání na mobilu: první doslovný úryvek se zvýrazněnými slovy | Search results on a phone: the first verbatim excerpt with highlighted words |
| `speech-desktop.png`, `speech-desktop-dark.png` | Čtečka přepisu po otevření z výsledku: zvýrazněný odstavec, odkaz na originál na psp.cz, řečníci na stránce, mapa jednacího dne | Stenozáznam v Rozpravě se zvýrazněným odstavcem projevu otevřeného z výsledku hledání a odkazem na originál na psp.cz | A transcript in Rozprava with the paragraph opened from a search result highlighted and a link to the original on psp.cz |
| `speech-mobile.png`, `speech-mobile-dark.png` | Čtečka přepisu na mobilu | Stenozáznam na mobilu se zvýrazněným odstavcem projevu | A transcript on a phone with the speech paragraph highlighted |
| `quote-card-desktop.png`, `quote-card-desktop-dark.png` | Karta citace: zdrojový odstavec vlevo, náhled karty s doslovnou citací, jménem, datem, schůzí a stranou přepisu | Karta citace: doslovný úsek projevu se jménem řečníka, datem, číslem schůze a strany přepisu | Quote card: a verbatim passage of a speech with the speaker's name, date, sitting and transcript page |
| `quote-card-mobile.png`, `quote-card-mobile-dark.png` | Volba formátu, tlačítko „Stáhnout PNG“ a náhled karty na mobilu | Karta citace na mobilu s volbou formátu a tlačítkem pro stažení PNG | Quote card on a phone with the size options and a button to download the PNG |

U tmavých variant doplň do alt textu „(tmavý režim)“ / „(dark mode)“.
Doporučené použití: teaser = `results-desktop.png` + `results-mobile.png`;
hlavička případové studie = `results-desktop.png`; galerie = zbytek.
Pro Open Graph obrázek případové studie můžeš použít `results-desktop.png`.

## 8. Pravidla

- **Nic nevymýšlej.** Žádná čísla, citace, výsledky, ocenění, uživatelé ani
  partneři mimo část „Fakta“. Žádné superlativy („nejlepší“, „revoluční“,
  „první“) a marketingové fráze; věcný tón.
- **Plánované jasně označ** a odděl od hotového, v obou jazycích stejně.
- Do textů nepřidávej osobní plány, jména výzkumníků, kontakty ani názvy
  institucí.
- **Přístupnost:** alt texty z tabulky; kontrast textu podle WCAG AA (hořčicová
  a červená jen jako plochy nebo velký text, ne drobný text na off-white);
  štítek stavu čitelný bez barvy; správná hierarchie nadpisů; `lang="cs"` /
  `lang="en"` u obsahu; viditelný fokus; žádný obsah dostupný jen přes hover;
  respektuj `prefers-reduced-motion`.
- Obě jazykové verze musí obsahovat stejné informace.
- Žádné nové závislosti, pokud nejsou nezbytné; když ano, nejdřív se zeptej.
- **Necommituj a nepushuj bez mé kontroly.** Na konci spusť lint, typecheck
  a build, ukaž diff a napiš, co jsi nemohl ověřit.
