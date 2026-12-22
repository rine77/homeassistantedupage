<!--
Translation: sk
Source: README.md
Source commit: 3885b30
Source blob: 6bb992621dc90285477d82be9744c27b842a7f5a
-->

<p align="center">
  <img src="custom_components/homeassistantedupage/brand/icon@2x.png" alt="EduPage for Home Assistant" width="160">
</p>

<h1 align="center">EduPage for Home Assistant</h1>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Default-orange.svg" alt="HACS"></a>
  <a href="https://github.com/rine77/homeassistantedupage/actions/workflows/hassfest.yml"><img src="https://github.com/rine77/homeassistantedupage/actions/workflows/hassfest.yml/badge.svg" alt="Validate with hassfest"></a>
  <a href="https://github.com/rine77/homeassistantedupage/actions/workflows/tests.yml"><img src="https://github.com/rine77/homeassistantedupage/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://www.buymeacoffee.com/rine77"><img src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-yellow?logo=buymeacoffee&logoColor=black" alt="Support"></a>
</p>

<p align="center">
  <a href="README.md">English</a> |
  <b>Slovenčina</b> |
  <a href="README.pl.md">Polski</a> |
  <a href="README.de.md">Deutsch</a>
</p>

EduPage for Home Assistant je neoficiálna vlastná integrácia pre školský informačný systém [EduPage](https://www.edupage.org/). Importuje školské údaje do Home Assistant, aby sa dali zobrazovať v kalendároch a na ovládacích paneloch alebo používať v šablónach, skriptoch a automatizáciách.

Integrácia je založená na knižnici Pythonu [edupage-api](https://github.com/EdupageAPI/edupage-api).

> [!NOTE]
> [Anglická verzia dokumentácie](README.md) je referenčnou verziou. Preklady môžu byť oproti anglickej verzii aktualizované s oneskorením.

> [!IMPORTANT]
> Tento projekt nie je pridružený k EduPage ani nie je podporovaný spoločnosťou EduPage. Informácie dostupné v Home Assistant závisia od funkcií povolených školou a oprávnení účtu EduPage.

## Podporované typy účtov

| Typ účtu | Stav |
| --- | --- |
| Žiak | Podporovaný |
| Rodič | Podporovaný |
| Učiteľ | Vo vývoji |

Podpora učiteľských účtov sa momentálne vyvíja a overuje v spolupráci s testermi z komunity. Informácie o prebiehajúcom pilotnom projekte nájdete v [#162](https://github.com/rine77/homeassistantedupage/issues/162) a [#170](https://github.com/rine77/homeassistantedupage/pull/170).

Dostupnosť funkcií závisí od oprávnení účtu, konfigurácie školy a možností API EduPage.

## Stav projektu a plán vývoja

Integrácia je aktívne udržiavaná a smeruje k stabilnej verzii 1.0.

Naše aktuálne priority vývoja sú:

- Spoľahlivosť a správa účtov
- Podpora učiteľských účtov
- Používateľské prostredie pre žiakov a rodičov
- Integrácia s Home Assistant vhodná na automatizáciu
- Kvalita a udržiavateľnosť

Ciele vývoja, kritériá vydania a diskusie komunity nájdete v [Road to 1.0 – The Next Chapter](https://github.com/rine77/homeassistantedupage/discussions/172).

Plán vývoja opisuje priority vývoja, nie pevný harmonogram vydávania verzií.

<details>
<summary>Obsah</summary>

- [Funkcie](#funkcie)
- [Inštalácia](#inštalácia)
- [Konfigurácia](#konfigurácia)
- [Overovanie a opätovné overovanie](#overovanie-a-opätovné-overovanie)
- [Entity](#entity)
- [Kalendáre](#kalendáre)
- [Zoznam domácich úloh](#zoznam-domácich-úloh)
- [Súhrnné senzory úloh](#súhrnné-senzory-úloh)
- [Senzory známok](#senzory-známok)
- [Slovné hodnotenia](#slovné-hodnotenia)
- [Upozornenia](#upozornenia)
- [Senzory suplovania a zvonenia](#senzory-suplovania-a-zvonenia)
- [Služby](#služby)
- [Interval aktualizácie](#interval-aktualizácie)
- [Riešenie problémov](#riešenie-problémov)
- [Súkromie a bezpečnosť](#súkromie-a-bezpečnosť)
- [Hlásenie problému](#hlásenie-problému)
- [Zapojenie do projektu](#zapojenie-do-projektu)
- [Podpora](#podpora)
- [Poďakovanie](#poďakovanie)
- [Licencia](#licencia)

</details>

## Funkcie

- Kalendár vyučovacích hodín s nadchádzajúcimi a zrušenými hodinami
- Kalendár školskej jedálne pre desiatu, obed a olovrant
- Kalendár úloh s termínmi domácich úloh a písomiek
- Konfigurovateľné senzory známok pre jednotlivé predmety
- Senzor upozornení zahŕňajúci všetky dostupné typy udalostí EduPage
- Entita udalostí vhodná na automatizácie pri nových známkach, domácich úlohách, správach, písomkách, zmenách rozvrhu, príchode do školy a poznámkach k správaniu
- Zoznam domácich úloh iba na čítanie s termínmi a stavom splnenia
- Súhrnné senzory nesplnených domácich úloh, úloh po termíne, najbližšieho termínu a nadchádzajúcich písomiek
- Štruktúrované údaje upozornení s obmedzenou veľkosťou pre ovládacie panely a automatizácie
- Senzory zmien rozvrhu a neprítomných učiteľov
- Senzor zobrazujúci čas najbližšieho školského zvonenia
- Senzory priemeru známok za prvý a druhý polrok
- Služby na výber, odhlásenie a hodnotenie jedál
- Slovné hodnotenia a poznámky k správaniu poskytované EduPage
- Služba na odosielanie správ EduPage
- Viacerí žiaci a účty EduPage prostredníctvom samostatných konfiguračných záznamov
- Moderné dvojfaktorové overovanie pomocou kódu z aplikácie
- Interaktívne opätovné overenie po vypršaní platnosti uloženej relácie
- Preklady do češtiny, angličtiny, nemčiny, poľštiny, slovenčiny a španielčiny
- Obnovenie posledných známych stavov senzorov po reštarte Home Assistant alebo dočasnom výpadku EduPage
- Diagnostika s ochranou súkromia na riešenie problémov s možnosťami účtu, čiastočnými chybami údajov, filtrovaním žiakov, úlohami a metadátami známok

## Inštalácia

Aktuálna verzia vyžaduje Home Assistant 2025.1.4 alebo novší. Verzia 0.8.0 a novšie už vyžadovali Home Assistant 2023.11.0, pretože integrácia poskytuje natívnu entitu zoznamu úloh.

### HACS

1. Otvorte **HACS** v Home Assistant.
2. Vyberte **Integrácie**.
3. Vyhľadajte **EduPage** alebo **homeassistantedupage**.
4. Nainštalujte integráciu.
5. Po zobrazení výzvy reštartujte Home Assistant.

### Manuálna inštalácia

1. Stiahnite toto úložisko.
2. Skopírujte `custom_components/homeassistantedupage` do adresára `custom_components` v konfigurácii Home Assistant.
3. Reštartujte Home Assistant.

Výsledná štruktúra adresárov by mala vyzerať takto:

```text
config/
└── custom_components/
    └── homeassistantedupage/
        ├── __init__.py
        ├── manifest.json
        └── ...
```

## Konfigurácia

Nasledujúce pokyny platia pre podporované žiacke a rodičovské účty. Podpora učiteľských účtov zatiaľ nie je všeobecne dostupná.

1. Otvorte **Nastavenia → Zariadenia a služby** v Home Assistant.
2. Vyberte **Pridať integráciu**.
3. Vyhľadajte **EduPage**.
4. Zadajte používateľské meno EduPage, heslo a subdoménu školy.
5. Ak sa zobrazí výzva, vykonajte dvojfaktorové overenie.
6. Vyberte žiaka, ktorého údaje chcete importovať.

Pri adrese školy, ako je `https://example.edupage.org`, zadajte ako subdoménu `example`.

Pre každého žiaka, ktorého údaje chcete sprístupniť, vytvorte samostatný konfiguračný záznam. Platí to aj vtedy, keď jeden účet obsahuje viacerých žiakov alebo keď viaceré účty EduPage používajú rovnakú doménu školy.

## Overovanie a opätovné overovanie

Integrácia podporuje moderný postup dvojfaktorového overovania EduPage pomocou kódu z aplikácie. Pri bežnej prevádzke Home Assistant opätovne používa uloženú reláciu PHP a pri každej aktualizácii nevyžaduje nový dvojfaktorový kód.

Od verzie 0.4.0 novo nakonfigurované a opätovne overené záznamy neukladajú heslo EduPage. Ukladajú používateľské meno, subdoménu, vybraného žiaka a identifikátor relácie PHP potrebný na pravidelné získavanie údajov. Ak platnosť relácie vyprší alebo sa relácia stane neplatnou, Home Assistant spustí postup opätovného overovania a znova požiada o heslo.

Identifikátor relácie PHP umožňuje prístup k relácii EduPage a je potrebné s ním zaobchádzať ako s citlivým údajom.

## Entity

Presné identifikátory entít prideľuje Home Assistant a môžu sa líšiť od príkladov v tomto dokumente.

| Entita | Stav | Podrobnosti |
| --- | --- | --- |
| Kalendár vyučovacích hodín | Aktuálna alebo nasledujúca hodina | Rozvrh a zrušené hodiny ako udalosti kalendára |
| Kalendár jedálne | Aktuálne alebo nasledujúce jedlo | Udalosti pre desiatu, obed a olovrant |
| Kalendár úloh | Aktuálna alebo nasledujúca úloha | Termíny domácich úloh a písomky ako celodenné udalosti |
| Senzor predmetu | Počet známok | Podrobnosti známok v atribútoch |
| Senzor slovných hodnotení | Počet slovných hodnotení | Slovné hodnotenia a dostupné poznámky k správaniu |
| Senzor upozornení | Počet upozornení | Štruktúrované udalosti, počty udalostí a staršie ploché atribúty |
| Entita udalostí | Časová pečiatka poslednej podporovanej udalosti | Nová známka, domáca úloha, správa, písomka, zmena rozvrhu, príchod a poznámka k správaniu |
| Zoznam domácich úloh | Počet nesplnených domácich úloh | Natívne položky zoznamu úloh iba na čítanie s termínmi a stavom splnenia |
| Senzor nesplnených domácich úloh | Počet nesplnených domácich úloh | Zahŕňa úlohy s dátumom aj bez dátumu |
| Senzor domácich úloh po termíne | Počet domácich úloh po termíne | Nesplnené domáce úlohy s termínom pred dnešným dňom |
| Senzor najbližšieho termínu domácej úlohy | Dátum najbližšieho termínu | Predmet, text úlohy a zostávajúce dni v atribútoch |
| Senzor nadchádzajúcich písomiek | Počet nadchádzajúcich písomiek | Písomky s dátumom naplánované na dnes alebo neskôr |
| Senzor zmien rozvrhu | Počet dnešných zmien | Dotknutá trieda, hodina, názov a akcia |
| Senzor neprítomných učiteľov | Počet dnes neprítomných učiteľov | Mená učiteľov a identifikátory osôb |
| Senzor najbližšieho zvonenia | Čas najbližšieho zvonenia | Typ a čas zvonenia |
| Senzor priemeru za prvý polrok | Číselný priemer známok | Počet známok a priemery jednotlivých predmetov |
| Senzor priemeru za druhý polrok | Číselný priemer známok | Počet známok a priemery jednotlivých predmetov |

Veľký počet entít po nastavení môže byť normálny, pretože EduPage môže vrátiť všetky predmety ponúkané školou vrátane tých, ktoré vybraný žiak nenavštevuje, a položiek pripomínajúcich triedy. Otvorte **Nastavenia → Zariadenia a služby → EduPage → Konfigurovať** a zmeňte možnosti. Dialóg ponúka **Všeobecné nastavenia** pre horizont rozvrhu (`timetable_days`, 1-28 dní, predvolene 14) a načítavanie jedálnych lístkov (`fetch_canteen`, predvolene zapnuté) a **Výber predmetov** pre predmety, pre ktoré sa majú vytvoriť senzory známok. Zmena všeobecných nastavení nikdy nezmení výber predmetov a výber predmetov riadi iba senzory jednotlivých predmetov. Všeobecné nastavenia ovplyvňujú kalendár rozvrhu a kalendár jedálne. Vypnutie načítavania jedálne preskočí všetky požiadavky na jedáleň; kalendár jedálne zostane dostupný, ale prázdny.

**Výber predmetov** zobrazuje predmety dostupné pri otvorení dialógu a počas otvoreného dialógu tento zoznam nemení, takže aktualizácia na pozadí nemôže stratiť uložený výber. Skôr vybrané predmety, ktoré momentálne chýbajú, zostávajú uložené a zrušenie výberu sa vzťahuje na ponúkané predmety. Existujúce inštalácie naďalej sprístupňujú všetky vrátené predmety, kým nie je výber výslovne uložený; uloženie predvoleného predvybraného výberu zachová toto dynamické správanie. Ak zrušíte výber všetkých ponúkaných predmetov, deaktivujú sa senzory známok pre tieto predmety; skôr uložené predmety, ktoré sa neponúkajú, zostávajú vybrané.

Ak EduPage neponúka žiadne predmety a zatiaľ nebol uložený žiadny výber, dialóg výberu predmetov zobrazí zaškrtávacie políčko na výslovné nevytvorenie žiadnych senzorov predmetov. Ak zostane nezaškrtnuté, zachová sa dynamické správanie; skôr uložený výber zostáva zachovaný.

### Názvy entít

Predvolené názvy entít používajú iniciály žiaka, aby zostali krátke aj pri konfigurácii viacerých žiakov. Napríklad entity pre `Max Example` majú názvy `[ME] Mathematics`, `[ME] Homework` a `[ME] Timetable`.

Základné jedinečné identifikátory zostávajú nezmenené. Existujúce identifikátory entít, odkazy na ovládacích paneloch, automatizácie a názvy upravené používateľom preto zostanú pri aktualizácii zo staršej verzie zachované.

## Kalendáre

### Kalendár vyučovacích hodín

Otvorte **Kalendár** na bočnom paneli Home Assistant a zobrazte importovaný rozvrh. Stav entity kalendára zvyčajne predstavuje iba práve aktívnu alebo nasledujúcu udalosť. Ďalšie hodiny zostávajú dostupné v kalendári.

Zrušené hodiny sú zahrnuté a označené predponou `[Canceled]`.

Príklad karty ovládacieho panela:

```yaml
type: calendar
entities:
  - calendar.edupage_example_student
initial_view: listWeek
```

Nahraďte ukážkový identifikátor entity identifikátorom kalendára vytvoreného vo vašom systéme.

### Získavanie udalostí kalendára v automatizácii

Použite `calendar.get_events`, keď automatizácia potrebuje viac než aktuálnu alebo nasledujúcu udalosť:

```yaml
action: calendar.get_events
target:
  entity_id: calendar.edupage_example_student
data:
  duration:
    hours: 24
response_variable: school_agenda
```

Premennú s odpoveďou možno následne spracovať pomocou akcií so šablónami, napríklad na určenie prvej vyučovacej hodiny dňa.

Podrobnosti nájdete v [dokumentácii kalendára Home Assistant](https://www.home-assistant.io/integrations/calendar/).

### Kalendár jedálne

Kalendár jedálne sa vytvára aj vtedy, keď momentálne nie je dostupný jedálny lístok. Ak to škola podporuje a načítavanie jedálne je zapnuté, obsahuje udalosti pre desiatu, obed a olovrant na najbližších 14 dní.

Chýbajúci alebo prázdny jedálny lístok teda znamená prázdny kalendár, nie vynechanie entity. Nie každá škola používa funkciu jedálne v EduPage.

### Kalendár úloh

Kalendár úloh spája termíny domácich úloh a písomky vrátené systémom EduPage. Obidva druhy sa zobrazujú ako celodenné udalosti v príslušný deň. Domáce úlohy, ktoré EduPage označuje ako splnené, zostávajú viditeľné a sú označené predponou `[Completed]`.

Kalendár sa vytvára aj vtedy, keď momentálne nie je dostupná žiadna úloha. Jeho obsah závisí od upozornení vrátených systémom EduPage, takže staršie položky môžu zmiznúť, keď EduPage prestane zahŕňať ich upozornenia.

Príklad karty ovládacieho panela:

```yaml
type: calendar
entities:
  - calendar.edupage_assignments_example_student
initial_view: listWeek
```

Vyššie uvedenú akciu `calendar.get_events` možno použiť aj s touto entitou na získavanie termínov domácich úloh a písomiek pre automatizácie.

## Zoznam domácich úloh

Integrácia vytvára natívnu entitu zoznamu úloh Home Assistant pre každého žiaka, aj keď EduPage momentálne nevracia žiadne domáce úlohy. Jej stav je počet nesplnených domácich úloh. Každá položka môže obsahovať predmet, text úlohy, termín, stav splnenia a autora.

Entita je iba na čítanie, pretože API EduPage momentálne sprístupňuje upozornenia na domáce úlohy, ale neposkytuje podporovanú metódu na ich úpravu. Položky odrážajú upozornenia na domáce úlohy dostupné integrácii, takže staršie úlohy môžu zmiznúť, keď EduPage prestane vracať ich upozornenia.

Použite `todo.get_items` na získanie nesplnených domácich úloh v automatizácii:

```yaml
action: todo.get_items
target:
  entity_id: todo.edupage_homework_example_student
data:
  status:
    - needs_action
response_variable: homework
```

Nahraďte ukážkový identifikátor entity identifikátorom zoznamu úloh vytvoreného vo vašom systéme.

## Súhrnné senzory úloh

Štyri senzory poskytujú stručné stavy pre ovládacie panely a automatizácie:

- **Nesplnené domáce úlohy** počíta každé upozornenie na nesplnenú domácu úlohu vrátane úloh bez termínu.
- **Domáce úlohy po termíne** počíta nesplnené domáce úlohy s termínom pred dnešným dňom.
- **Najbližší termín domácej úlohy** sprístupňuje najbližší termín nesplnenej úlohy od dnešného dňa. Atribúty zahŕňajú predmet, text úlohy a počet zostávajúcich dní.
- **Nadchádzajúce písomky** počíta písomky s dátumom naplánované na dnes alebo neskôr.

Všetky štyri senzory zachovávajú posledný známy stav počas dočasného výpadku upozornení EduPage a sprístupňujú `data_stale: true`, kým je hodnota neaktuálna.

Príklad karty entít:

```yaml
type: entities
title: School overview
entities:
  - entity: sensor.edupage_open_homework_example_student
    name: Open homework
  - entity: sensor.edupage_overdue_homework_example_student
    name: Overdue homework
  - entity: sensor.edupage_next_homework_deadline_example_student
    name: Next deadline
  - entity: sensor.edupage_upcoming_exams_example_student
    name: Upcoming exams
```

Nahraďte ukážkové identifikátory entít identifikátormi senzorov vytvorených vo vašom systéme.

## Senzory známok

Integrácia predvolene vytvára senzor pre každý predmet vrátený systémom EduPage. Vyššie opísaný výber predmetov možno použiť na obmedzenie počtu týchto senzorov. Stav každého senzora je počet importovaných známok daného predmetu. Podrobnosti známok sú dostupné ako očíslované atribúty, napríklad:

```yaml
student:
  id: 12345
  name: Example Student
grade_1_title: Written test
grade_1_grade_n: 2
grade_1_date: "2026-08-20 08:00:00"
grade_1_teacher: Example Teacher
```

V závislosti od informácií poskytnutých školou môžu atribúty zahŕňať aj maximálny počet bodov, percentá, priemery triedy a komentáre učiteľov.

Na pohodlný prístup k najnovšej známke každý senzor predmetu sprístupňuje aj nasledujúce atribúty:

- `latest_grade`
- `latest_grade_title`
- `latest_grade_date`
- `latest_grade_teacher`
- `latest_grade_comment`
- `latest_grade_percent`
- `latest_grade_max_points`
- `latest_grade_class_avg_grade`

Najnovšia známka sa určuje podľa dátumu, nie podľa poradia, v akom EduPage známky vracia. Voliteľné atribúty sa vynechávajú, keď škola neposkytuje príslušné informácie.

Prezrite si senzor v časti **Nástroje pre vývojárov → Stavy**, aby ste zistili jeho skutočný identifikátor entity a atribúty.

Príklad šablóny:

```jinja2
{{ state_attr('sensor.edupage_example_student_mathematics',
              'grade_1_grade_n') }}
```

### Senzory polročných priemerov

Samostatné senzory sprístupňujú aritmetický priemer číselných známok za prvý a druhý polrok. Nečíselné známky sa pri výpočte priemeru ignorujú. Ich atribúty zahŕňajú:

- `school_year`
- `term`
- `grade_count`
- `grade_average`
- `subject_averages`

Ak nie sú dostupné žiadne číselné známky, senzor hlási neznámu hodnotu.

### Slovné hodnotenia

Každý žiak má senzor **Slovné hodnotenia**. Jeho stav je celkový počet položiek vrátených rozhraním API textových známok EduPage za aktuálne klasifikačné obdobie. Zahŕňa poznámky k správaniu, keď ich API poskytuje. Atribút `assessments` obsahuje až 50 položiek, od najnovšej položky s dátumom, s poľami `id`, `text`, `type`, `date`, `subject_id` a `subject`. Položky bez dátumu nasledujú za položkami s dátumom. `latest` obsahuje prvú sprístupnenú položku alebo `null`, ak nemožno sprístupniť žiadnu položku. `latest_with_text` obsahuje najnovšiu položku s neprázdnym komentárom, aj keď je mimo sprístupneného zoznamu. Komentáre obsahujúce iba biele znaky sa pri tomto atribúte ignorujú. Položka, ktorá je príliš veľká a nezmestí sa do veľkostného limitu atribútov, sa nesprístupní. Typy sú pôvodné hodnoty EduPage; neinterpretujú sa ako pozitívne alebo negatívne správanie. Výber predmetov pre senzory číselných známok tieto hodnotenia neskrýva.

Zoznam atribútov je obmedzený aj veľkosťou: `assessments_exposed` a `assessments_truncated` informujú o rozsahu sprístupnených údajov. Počet zahŕňa všetky vrátené položky. Pri neúspešnom voliteľnom načítaní zostávajú zachované posledný známy počet a atribúty s `data_stale: true`. Bez predchádzajúcej hodnoty je senzor nedostupný. API 0.13.0 môže zlyhať pri účtoch bez kolekcie textových známok a preskakuje položky bez identifikátora predmetu; takéto údaje integrácia v súčasnosti nedokáže sprístupniť. Diagnostika obsahuje iba stav načítania a počet položiek, nikdy obsah hodnotení.

Existujúce senzory predmetov sprístupňujú zodpovedajúce položky aj pod `text_assessments` spolu s `text_assessments_count`, `text_assessments_exposed`, `text_assessments_truncated`, `text_assessments_latest` a `text_assessments_latest_with_text`. Tieto atribúty neovplyvňujú počet ani priemer číselných známok. Ich nezávislá aktuálnosť je vyjadrená atribútom `text_assessments_data_stale`; slovné hodnotenia uložené vo vyrovnávacej pamäti pretrvávajú pri dočasných chybách načítania a reštartoch. Prehľad zostáva dostupný nezávisle od toho, ktoré senzory predmetov sú vybrané.

Príklad karty Markdown na ovládacom paneli (nahraďte identifikátor entity vlastným):

```yaml
type: markdown
title: Latest text assessment
content: >-
  {% set latest = state_attr('sensor.edupage_text_assessments_student', 'latest_with_text') %}
  {% if latest %}
  **{{ latest.subject or 'General' }}** — {{ latest.date or 'No date' }}

  {{ latest.text or 'No text' }}
  {% else %}
  No text assessment available.
  {% endif %}
```

## Upozornenia

Senzor upozornení počíta všetky typy upozornení vrátené systémom EduPage. Jeho atribút `events` obsahuje najnovšie udalosti, ktoré sa bezpečne zmestia do veľkostného limitu atribútov záznamníka (Recorder) v Home Assistant, s dodatočným pevným limitom 50 udalostí.

```yaml
id: 123456
type: homework
text: Complete exercises 1–5
timestamp: "2026-09-03 10:30:00"
deadline: "2026-09-05"
subject: Mathematics
author: Example Teacher
```

Atribút `type_counts` obsahuje počet udalostí zoskupených podľa typu.

Atribút `event_count` vždy obsahuje celkový počet upozornení vrátených systémom EduPage. `events_exposed` uvádza počet podrobností udalostí zahrnutých v atribútoch senzora, zatiaľ čo `events_truncated` signalizuje, že ďalšie udalosti boli vynechané, aby sa neprekročil limit záznamníka.

Na zachovanie spätnej kompatibility integrácia sprístupňuje rovnaké zahrnuté udalosti aj ako ploché atribúty, napríklad `event_1_text`, `event_1_deadline` a `event_1_subject`. Štruktúrovaná a plochá reprezentácia sa skracujú spoločne, takže vždy odkazujú na rovnakú množinu udalostí.

Príklad karty Markdown:

```yaml
type: markdown
title: Latest EduPage notification
content: >-
  {% set entity = 'sensor.edupage_notification_example_student' %}
  {% set events = state_attr(entity, 'events') or [] %}
  {% if events %}
    **{{ events[0].subject or events[0].type }}**

    {{ events[0].text }}

    Deadline: {{ events[0].deadline or 'not provided' }}
  {% else %}
    No notifications available.
  {% endif %}
```

### Používanie udalostí EduPage v automatizáciách

Entita udalostí mení svoj stav vždy, keď po spustení integrácie príde nová podporovaná položka časovej osi EduPage. Existujúce upozornenia tvoria východiskový stav a pri nastavovaní ani po reštarte Home Assistant sa opätovne nevysielajú.

Rovnaké typy udalostí sú dostupné ako spúšťače zariadenia vo vizuálnom editore automatizácií Home Assistant. Vyberte zariadenie EduPage daného žiaka a potom požadovaný spúšťač, napríklad **Bola prijatá nová známka** alebo **Bola prijatá nová domáca úloha**. Údaje spúšťača obsahujú rovnaké štruktúrované atribúty ako entita udalostí.

Podporované typy udalostí Home Assistant sú:

- `new_grade`
- `new_homework`
- `new_message`
- `new_exam`
- `timetable_change`
- `arrival_at_school`
- `new_note` (poznámka k správaniu: pochvala alebo pokarhanie, EduPage „Včielka“)

Príklad spúšťača automatizácie:

```yaml
triggers:
  - trigger: state
    entity_id: event.edupage_events_example_student
conditions:
  - condition: template
    value_template: "{{ trigger.to.attributes.event_type == 'new_homework' }}"
actions:
  - action: notify.notify
    data:
      title: New homework
      message: >-
        {{ trigger.to.attributes.subject or 'EduPage' }}:
        {{ trigger.to.attributes.text }}
```

V závislosti od udalosti môžu atribúty zahŕňať identifikátor udalosti EduPage, žiaka, predmet, autora, časovú pečiatku, termín, stav splnenia, označenie hviezdičkou a ďalšie nespracované údaje udalosti. Udalosť príchodu predstavuje iba zaznamenaný príchod; nejde o spoľahlivý nepretržitý stav prítomnosti.

Udalosti nových známok navyše sprístupňujú štruktúrované informácie o známke, keď sú dostupné, vrátane známky, percenta, maximálneho počtu bodov, priemeru triedy, názvu, komentára a učiteľa. EduPage používa rozdielne identifikátory pre udalosti časovej osi a známky; integrácia pred pridaním týchto atribútov vyhľadáva priame aj vnorené odkazy.

Poznámky k správaniu (typ časovej osi EduPage `vcelicka`, pochvaly a pokarhania) neobsahujú voľný text. Udalosti nových poznámok a senzor upozornení sprístupňujú kategóriu poznámky ako `note_label` (napríklad *Nerešpektuje pokyny učiteľa*) a pôvodný kód kategórie ako `note_type`; `text` v prípade chýbajúceho textu použije názov kategórie. V senzore upozornení sú obe polia dostupné aj ako staršie ploché atribúty (`event_N_note_label`, `event_N_note_type`) a vynechávajú sa, ak ich EduPage neposkytuje.

Keďže poznámka k správaniu sa týka konkrétnej osoby a rodičovský účet zdieľa jednu časovú os pre súrodencov, udalosť `new_note` sa vysiela iba vtedy, keď je možné poznámku spoľahlivo priradiť k žiakovi: príjemca sa musí zhodovať so žiakom podľa identifikátora osoby alebo celého mena (bez rozlišovania veľkých a malých písmen a diakritiky). Poznámky s chýbajúcim, celoškolským, triednym, skupinovým alebo inak nejednoznačným príjemcom sa nevysielajú ako udalosti. Senzor upozornení naďalej uvádza všetky položky časovej osi bez zmeny.

Momentálne neexistuje samostatná karta EduPage pre ovládací panel. Namiesto nej možno použiť štandardné karty Home Assistant pre kalendár, entity, Markdown a šablóny.

## Senzory suplovania a zvonenia

Senzor zmien rozvrhu sprístupňuje zmeny nahlásené na aktuálny deň. Jeho stav je počet zmien, pričom podrobnosti sú uložené v atribútoch `change_N_*`.

Senzor neprítomných učiteľov uvádza počet neprítomných učiteľov v aktuálny deň a sprístupňuje ich mená a identifikátory osôb ako atribúty.

Senzor najbližšieho zvonenia zobrazuje najbližší dostupný čas školského zvonenia a informáciu, či oznamuje vyučovaciu hodinu alebo prestávku.

Tieto entity môžu zostať prázdne alebo nedostupné, keď škola nezverejňuje príslušné údaje prostredníctvom EduPage.

## Služby

Integrácia registruje nasledujúce služby v doméne `homeassistantedupage`:

| Služba | Účel |
| --- | --- |
| `homeassistantedupage.choose_meal` | Výber menu pre konkrétny dátum a typ jedla |
| `homeassistantedupage.sign_off_meal` | Odhlásenie vybraného jedla |
| `homeassistantedupage.rate_meal` | Hodnotenie množstva a kvality jedla |
| `homeassistantedupage.send_message` | Odoslanie správy žiakom alebo učiteľom |

Služby sa zobrazujú ako akcie v editoroch automatizácií a skriptov Home Assistant.

### Výber jedla

```yaml
action: homeassistantedupage.choose_meal
data:
  date: "2026-09-04"
  meal_type: lunch
  number: 2
```

Podporované typy jedál sú `snack`, `lunch` a `afternoon_snack`. Čísla menu sú v rozsahu od 1 do 8.

### Odhlásenie jedla

```yaml
action: homeassistantedupage.sign_off_meal
data:
  date: "2026-09-04"
  meal_type: lunch
```

### Hodnotenie jedla

```yaml
action: homeassistantedupage.rate_meal
data:
  date: "2026-09-04"
  meal_type: lunch
  menu_number: "2"
  quantity: 8
  quality: 9
```

Obidve hodnotenia používajú stupnicu od 1 do 10. Hodnotenie je možné iba vtedy, keď EduPage poskytuje objekt hodnotenia pre dané menu.

### Odoslanie správy

```yaml
action: homeassistantedupage.send_message
data:
  recipients:
    - "12345"
    - "Example Teacher"
  body: "Please bring your homework tomorrow."
```

Príjemcov možno určiť pomocou číselného identifikátora osoby v EduPage alebo presného mena bez rozlišovania veľkých a malých písmen. Pri neznámych príjemcoch volanie služby zlyhá namiesto toho, aby sa správa odoslala nesprávnej osobe.

### Výber účtu pre službu

Ak je načítaný iba jeden konfiguračný záznam EduPage, `entry_id` možno vynechať. Ak je načítaných viac záznamov, pri každom volaní služby sa musí určiť cieľový konfiguračný záznam:

```yaml
action: homeassistantedupage.choose_meal
data:
  entry_id: "01J4EXAMPLEENTRYID"
  date: "2026-09-04"
  meal_type: lunch
  number: 2
```

Neznámy `entry_id` sa zamietne. Zabraňuje to náhodnému vykonaniu akcie týkajúcej sa jedla alebo správy pre iný účet.

## Interval aktualizácie

Údaje EduPage sa načítavajú z cloudu približne každých 30 minút. Údaje rozvrhu sa načítavajú pre nastavený horizont (predvolene 14 dní). Údaje jedálne sa načítavajú na nasledujúcich 14 dní, keď je načítavanie jedálne zapnuté. Zmeny preto nemusia byť viditeľné okamžite.

### Dočasné výpadky a neaktuálne údaje

Ak je EduPage alebo niektorý z jeho dátových koncových bodov dočasne nedostupný, integrácia nenahradí posledné úspešne získané údaje koordinátora prázdnym výsledkom. Senzory známok, upozornení, súhrnu úloh, suplovania, zvonenia a polročných priemerov si podľa možnosti zachovávajú poslednú známu hodnotu a sprístupňujú `data_stale: true`, kým sa ich zdroj údajov opäť úspešne neaktualizuje.

Tým sa zabráni tomu, aby sa problém s pripojením javil ako skutočná nulová hodnota. Home Assistant naďalej zaznamenáva neúspešnú aktualizáciu koordinátora, takže výpadok zostáva viditeľný v stave integrácie a v diagnostike.

## Riešenie problémov

### Nezobrazujú sa žiadne entity

- Po inštalácii alebo aktualizácii integrácie reštartujte Home Assistant.
- V časti **Nastavenia → Systém → Denníky** skontrolujte správy obsahujúce `homeassistantedupage`.
- Overte správnosť používateľského mena, hesla a subdomény školy.
- Overte, či má vybraný účet prístup k údajom žiaka v EduPage.

### Dvojfaktorové overovanie zlyháva

- Použite aktuálny kód z aplikácie zobrazený systémom EduPage.
- Uistite sa, že Home Assistant má prístup k inštancii EduPage danej školy.
- Ak platnosť výzvy na overenie vypršala, spustite konfiguráciu znova.

### Home Assistant vyžaduje opätovné overenie

Platnosť uloženej relácie EduPage vypršala alebo sa relácia stala neplatnou. Zadajte heslo znova a v prípade potreby vykonajte dvojfaktorové overenie. Nové heslo sa používa na získanie relácie a neukladá sa do konfiguračného záznamu.

### Zobrazuje sa iba nasledujúca udalosť kalendára

Ide o normálne správanie kalendára Home Assistant. Otvorte panel Kalendár, použite kartu kalendára alebo zavolajte `calendar.get_events` na získanie všetkých udalostí za určité obdobie.

### Senzor predmetu nemá atribúty známok

Škola môže sprístupňovať predmet bez toho, aby zverejňovala známky z tohto predmetu. Senzor oznámi, že zatiaľ nie sú dostupné žiadne známky.

### Entita jedálne alebo suplovania je prázdna

Škola nemusí používať príslušnú funkciu EduPage, účet nemusí mať oprávnenie na prístup alebo momentálne nemusia byť dostupné žiadne relevantné údaje.

### Stiahnutie diagnostiky

Otvorte **Nastavenia → Zariadenia a služby → EduPage**, vyberte príslušný konfiguračný záznam, otvorte jeho ponuku a vyberte **Stiahnuť diagnostiku**. Správa obsahuje iba výslovne povolené technické informácie, ako sú prevádzkový stav, stavy aktualizácie a počty pre jednotlivé sekcie, názvy tried výnimiek, typy udalostí, štatistiky filtrovania žiakov, pokrytie polí známok, anonymizované dátové cesty a štatistiky prepojenia známok s udalosťami. Neobsahuje prihlasovacie údaje, identifikátory školy alebo žiakov, mená, známky, texty úloh, správy, podrobnosti rozvrhu ani opisy jedál. Správy výnimiek a nespracované údaje EduPage nie sú zahrnuté.

Priložte súbor diagnostiky k hláseniu chyby, keď údaje chýbajú, filtrovanie žiakov sa správa neočakávane alebo funkcia funguje v jednej škole, ale nie v inej.

## Súkromie a bezpečnosť

- Chráňte konfiguračný adresár Home Assistant a jeho zálohy.
- S uloženým identifikátorom relácie PHP zaobchádzajte ako s heslom.
- Nezverejňujte používateľské mená, heslá, identifikátory relácií, mená žiakov, známky, podrobnosti rozvrhu ani obsah správ.
- Pred priložením ladiacich denníkov k verejnému hláseniu odstráňte citlivé informácie. Ladiace denníky môžu obsahovať osobné školské údaje.
- Diagnostika integrácie je zámerne obmedzená na výslovne povolené informácie a obsahuje iba súhrnné informácie o dostupných funkciách. Pred verejným zdieľaním skontrolujte každý súbor.

Verzia 0.4.0 a novšie trvalo neukladajú heslo pre novo nakonfigurované alebo opätovne overené záznamy. Záznamy vytvorené staršími verziami môžu stále obsahovať predtým uložené heslo, kým sa znova neoveria alebo nevytvoria nanovo.

## Hlásenie problému

Pred otvorením hlásenia:

1. Aktualizujte integráciu na najnovšiu verziu.
2. Reštartujte Home Assistant.
3. Skontrolujte denníky Home Assistant.
4. Prehľadajte [existujúce hlásenia](https://github.com/rine77/homeassistantedupage/issues).
5. Stiahnite diagnostiku s ochranou súkromia pre dotknutý konfiguračný záznam.

Pri vytváraní hlásenia uveďte:

- verziu integrácie;
- verziu Home Assistant;
- typ účtu EduPage (žiak, rodič alebo učiteľ);
- stručný opis očakávaného a skutočného správania;
- relevantné správy denníka zbavené citlivých údajov;
- informáciu, či účet používa dvojfaktorové overovanie;
- informáciu, ktoré funkcie EduPage má škola povolené.

Nikdy nezverejňujte prihlasovacie údaje, identifikátory relácií PHP ani školské údaje umožňujúce identifikáciu osôb.

## Zapojenie do projektu

Projekt ťaží zo skúseností používateľov z rôznych krajín, škôl a s rôznymi typmi účtov EduPage.

Na to, aby ste prispeli, nemusíte byť vývojár.

Vítame:

- Príklady použitia z praxe a návrhy funkcií
- Testovanie vývojových verzií
- Hlásenia chýb a diagnostiku s ochranou súkromia
- Vylepšenia dokumentácie
- Preklady
- Príspevky do kódu a regresné testy

Zaujíma nás najmä spätná väzba od učiteľov a používateľov s rôznymi konfiguráciami účtov EduPage.

Na nápady a všeobecnú spätnú väzbu používajte GitHub Discussions a na reprodukovateľné chyby a konkrétne požiadavky na funkcie GitHub Issues.

Každý pull request by sa mal sústrediť na jednu tému a podľa možnosti obsahovať testy zmien správania.

- [Plán vývoja](https://github.com/rine77/homeassistantedupage/discussions/172)
- [Diskusie](https://github.com/rine77/homeassistantedupage/discussions)
- [Hlásenia](https://github.com/rine77/homeassistantedupage/issues)
- [Pull requesty](https://github.com/rine77/homeassistantedupage/pulls)

## Podpora

Ak je pre vás táto integrácia užitočná a chcete podporiť jej vývoj:

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-yellow?logo=buymeacoffee&logoColor=black)](https://www.buymeacoffee.com/rine77)

## Poďakovanie

Ďakujeme všetkým, ktorí prispeli kódom, testovaním, prekladmi, hláseniami a spätnou väzbou, ako aj správcom projektu [edupage-api](https://github.com/EdupageAPI/edupage-api).

## Licencia

Podrobnosti nájdete v [súbore licencie](LICENSE) v úložisku.