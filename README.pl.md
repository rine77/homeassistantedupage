<!--
Translation: pl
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
  <a href="README.sk.md">Slovenčina</a> |
  <b>Polski</b> |
  <a href="README.de.md">Deutsch</a>
</p>

EduPage for Home Assistant to nieoficjalna integracja niestandardowa z systemem informacji szkolnej [EduPage](https://www.edupage.org/). Importuje dane szkolne do Home Assistant, dzięki czemu można je wyświetlać w kalendarzach i na pulpitach lub wykorzystywać w szablonach, skryptach i automatyzacjach.

Integracja korzysta z biblioteki Pythona [edupage-api](https://github.com/EdupageAPI/edupage-api).

> [!NOTE]
> [Angielska wersja dokumentacji](README.md) jest wersją referencyjną. Tłumaczenia mogą być aktualizowane z opóźnieniem względem wersji angielskiej.

> [!IMPORTANT]
> Projekt nie jest powiązany z EduPage ani przez niego wspierany. Informacje dostępne w Home Assistant zależą od funkcji włączonych przez szkołę oraz uprawnień konta EduPage.

## Obsługiwane typy kont

| Typ konta | Status |
| --- | --- |
| Uczeń | Obsługiwane |
| Rodzic | Obsługiwane |
| Nauczyciel | W trakcie rozwoju |

Obsługa kont nauczycieli jest obecnie rozwijana i sprawdzana przez testerów ze społeczności. Informacje o trwającym pilotażu można znaleźć w [#162](https://github.com/rine77/homeassistantedupage/issues/162) i [#170](https://github.com/rine77/homeassistantedupage/pull/170).

Dostępność funkcji zależy od uprawnień konta, konfiguracji szkoły oraz możliwości API EduPage.

## Stan projektu i plan rozwoju

Integracja jest aktywnie utrzymywana i zmierza w kierunku stabilnej wersji 1.0.

Nasze obecne priorytety rozwoju to:

- Niezawodność i obsługa kont
- Obsługa kont nauczycieli
- Użyteczność dla uczniów i rodziców
- Integracja z Home Assistant dostosowana do automatyzacji
- Jakość i łatwość utrzymania

Cele rozwoju, kryteria wydania i dyskusje społeczności znajdują się w [Road to 1.0 – The Next Chapter](https://github.com/rine77/homeassistantedupage/discussions/172).

Plan rozwoju określa priorytety, a nie sztywny harmonogram wydań.

<details>
<summary>Spis treści</summary>

- [Funkcje](#funkcje)
- [Instalacja](#instalacja)
- [Konfiguracja](#konfiguracja)
- [Uwierzytelnianie i ponowne uwierzytelnianie](#uwierzytelnianie-i-ponowne-uwierzytelnianie)
- [Encje](#encje)
- [Kalendarze](#kalendarze)
- [Lista prac domowych](#lista-prac-domowych)
- [Sensory podsumowania zadań](#sensory-podsumowania-zadań)
- [Sensory ocen](#sensory-ocen)
- [Oceny opisowe](#oceny-opisowe)
- [Powiadomienia](#powiadomienia)
- [Sensory zastępstw i dzwonków](#sensory-zastępstw-i-dzwonków)
- [Usługi](#usługi)
- [Częstotliwość aktualizacji](#częstotliwość-aktualizacji)
- [Rozwiązywanie problemów](#rozwiązywanie-problemów)
- [Prywatność i bezpieczeństwo](#prywatność-i-bezpieczeństwo)
- [Zgłaszanie problemu](#zgłaszanie-problemu)
- [Współtworzenie projektu](#współtworzenie-projektu)
- [Wsparcie](#wsparcie)
- [Podziękowania](#podziękowania)
- [Licencja](#licencja)

</details>

## Funkcje

- Kalendarz lekcji z nadchodzącymi i odwołanymi lekcjami
- Kalendarz stołówki obejmujący drugie śniadania, obiady i podwieczorki
- Kalendarz zadań obejmujący terminy prac domowych i sprawdzianów
- Konfigurowalne sensory ocen dla poszczególnych przedmiotów
- Sensor powiadomień obejmujący wszystkie dostępne typy zdarzeń EduPage
- Encja zdarzeń przydatna w automatyzacjach dotyczących nowych ocen, prac domowych, wiadomości, sprawdzianów, zmian planu lekcji, przybycia do szkoły i uwag o zachowaniu
- Lista prac domowych tylko do odczytu, z terminami i stanem wykonania
- Sensory podsumowujące niewykonane i zaległe prace domowe, najbliższy termin oraz nadchodzące sprawdziany
- Ustrukturyzowane dane powiadomień o ograniczonej wielkości, do pulpitów i automatyzacji
- Sensory zmian planu lekcji i nieobecnych nauczycieli
- Sensor wskazujący godzinę następnego dzwonka szkolnego
- Sensory średnich ocen za pierwszy i drugi semestr
- Usługi wyboru, odwoływania i oceniania posiłków
- Oceny opisowe i uwagi o zachowaniu udostępniane przez EduPage
- Usługa wysyłania wiadomości EduPage
- Obsługa wielu uczniów i kont EduPage za pomocą osobnych wpisów konfiguracji
- Nowoczesne uwierzytelnianie dwuskładnikowe z kodem z aplikacji
- Interaktywne ponowne uwierzytelnianie po wygaśnięciu zapisanej sesji
- Tłumaczenia na język czeski, angielski, niemiecki, polski, słowacki i hiszpański
- Przywracanie ostatnich znanych stanów sensorów po ponownym uruchomieniu Home Assistant lub tymczasowych awariach EduPage
- Diagnostyka chroniąca prywatność, pomocna w rozwiązywaniu problemów z możliwościami konta, częściowymi błędami danych, filtrowaniem uczniów, zadaniami i metadanymi ocen

## Instalacja

Bieżąca wersja wymaga Home Assistant 2025.1.4 lub nowszego. Wersja 0.8.0 i nowsze wymagały już Home Assistant 2023.11.0, ponieważ integracja udostępnia natywną encję listy zadań.

### HACS

1. Otwórz **HACS** w Home Assistant.
2. Wybierz **Integracje**.
3. Wyszukaj **EduPage** lub **homeassistantedupage**.
4. Zainstaluj integrację.
5. Uruchom ponownie Home Assistant, gdy pojawi się odpowiedni komunikat.

### Instalacja ręczna

1. Pobierz to repozytorium.
2. Skopiuj `custom_components/homeassistantedupage` do katalogu `custom_components` w konfiguracji Home Assistant.
3. Uruchom ponownie Home Assistant.

Wynikowa struktura katalogów powinna wyglądać następująco:

```text
config/
└── custom_components/
    └── homeassistantedupage/
        ├── __init__.py
        ├── manifest.json
        └── ...
```

## Konfiguracja

Poniższe instrukcje dotyczą obsługiwanych kont uczniów i rodziców. Obsługa kont nauczycieli nie jest jeszcze powszechnie dostępna.

1. Otwórz **Ustawienia → Urządzenia i usługi** w Home Assistant.
2. Wybierz **Dodaj integrację**.
3. Wyszukaj **EduPage**.
4. Wprowadź nazwę użytkownika EduPage, hasło i subdomenę szkoły.
5. Przeprowadź uwierzytelnianie dwuskładnikowe, jeśli jest wymagane.
6. Wybierz ucznia, którego dane mają być importowane.

W przypadku adresu szkoły takiego jak `https://example.edupage.org` wpisz `example` jako subdomenę.

Utwórz osobny wpis konfiguracji dla każdego ucznia, którego dane chcesz udostępnić. Dotyczy to również sytuacji, gdy jedno konto obejmuje wielu uczniów lub kilka kont EduPage korzysta z tej samej domeny szkoły.

## Uwierzytelnianie i ponowne uwierzytelnianie

Integracja obsługuje nowoczesny mechanizm uwierzytelniania dwuskładnikowego EduPage z kodem z aplikacji. Podczas normalnej pracy Home Assistant ponownie wykorzystuje zapisaną sesję PHP i nie wymaga nowego kodu dwuskładnikowego przy każdej aktualizacji.

Od wersji 0.4.0 nowo skonfigurowane i ponownie uwierzytelnione wpisy nie przechowują hasła EduPage. Przechowują nazwę użytkownika, subdomenę, wybranego ucznia oraz identyfikator sesji PHP wymagany do okresowego pobierania danych. Jeśli sesja wygaśnie lub stanie się nieprawidłowa, Home Assistant uruchamia procedurę ponownego uwierzytelniania i ponownie prosi o hasło.

Identyfikator sesji PHP daje dostęp do sesji EduPage i należy go traktować jako dane wrażliwe.

## Encje

Dokładne identyfikatory encji są nadawane przez Home Assistant i mogą różnić się od przykładów w tym dokumencie.

| Encja | Stan | Szczegóły |
| --- | --- | --- |
| Kalendarz lekcji | Bieżąca lub następna lekcja | Plan lekcji i odwołane lekcje jako zdarzenia kalendarza |
| Kalendarz stołówki | Bieżący lub następny posiłek | Drugie śniadania, obiady i podwieczorki jako zdarzenia |
| Kalendarz zadań | Bieżące lub następne zadanie | Terminy prac domowych i sprawdziany jako zdarzenia całodniowe |
| Sensor przedmiotu | Liczba ocen | Szczegóły ocen w atrybutach |
| Sensor ocen opisowych | Liczba ocen opisowych | Oceny opisowe i dostępne uwagi o zachowaniu |
| Sensor powiadomień | Liczba powiadomień | Ustrukturyzowane zdarzenia, liczniki zdarzeń i starsze płaskie atrybuty |
| Encja zdarzeń | Znacznik czasu ostatniego obsługiwanego zdarzenia | Nowa ocena, praca domowa, wiadomość, sprawdzian, zmiana planu lekcji, przybycie do szkoły i uwaga o zachowaniu |
| Lista prac domowych | Liczba niewykonanych prac domowych | Natywne elementy listy zadań tylko do odczytu z terminami i stanem wykonania |
| Sensor niewykonanych prac domowych | Liczba niewykonanych prac domowych | Obejmuje prace z terminem i bez terminu |
| Sensor zaległych prac domowych | Liczba zaległych prac domowych | Niewykonane prace domowe z terminem przed dzisiejszą datą |
| Sensor najbliższego terminu pracy domowej | Data najbliższego terminu | Przedmiot, treść zadania i pozostałe dni w atrybutach |
| Sensor nadchodzących sprawdzianów | Liczba nadchodzących sprawdzianów | Sprawdziany z datą zaplanowane na dziś lub później |
| Sensor zmian planu lekcji | Liczba dzisiejszych zmian | Klasa, lekcja, tytuł i rodzaj zmiany |
| Sensor nieobecnych nauczycieli | Liczba nauczycieli nieobecnych dzisiaj | Nazwiska nauczycieli i identyfikatory osób |
| Sensor następnego dzwonka | Godzina następnego dzwonka | Rodzaj i godzina dzwonka |
| Sensor średniej pierwszego semestru | Średnia ocen liczbowych | Liczba ocen i średnie dla poszczególnych przedmiotów |
| Sensor średniej drugiego semestru | Średnia ocen liczbowych | Liczba ocen i średnie dla poszczególnych przedmiotów |

Duża liczba encji po konfiguracji może być zjawiskiem normalnym, ponieważ EduPage może zwracać wszystkie przedmioty oferowane przez szkołę, także te, na które wybrany uczeń nie uczęszcza, oraz pozycje odpowiadające klasom. Otwórz **Ustawienia → Urządzenia i usługi → EduPage → Konfiguruj**, aby zmienić opcje. Dialog oferuje **Ustawienia ogólne** dla zakresu planu lekcji (`timetable_days`, 1-28 dni, domyślnie 14) i pobierania menu stołówki (`fetch_canteen`, domyślnie włączone) oraz **Wybór przedmiotów** dla przedmiotów, dla których mają zostać utworzone sensory ocen. Zmiana ustawień ogólnych nigdy nie zmienia wyboru przedmiotów, a wybór przedmiotów steruje wyłącznie sensorami poszczególnych przedmiotów. Ustawienia ogólne wpływają na kalendarz planu lekcji i kalendarz stołówki. Wyłączenie pobierania stołówki pomija wszystkie żądania dotyczące stołówki; kalendarz stołówki pozostaje dostępny, ale pusty.

**Wybór przedmiotów** wyświetla przedmioty dostępne w chwili otwarcia dialogu i utrzymuje tę listę bez zmian przez cały czas otwartego dialogu, więc aktualizacja w tle nie może utracić zapisanego wyboru. Wcześniej wybrane przedmioty, których obecnie brakuje, pozostają zapisane, a odznaczenia dotyczą przedmiotów oferowanych. Istniejące instalacje nadal udostępniają wszystkie zwrócone przedmioty, dopóki wybór nie zostanie jawnie zapisany; zapisanie wstępnie zaznaczonego domyślnego wyboru zachowuje to dynamiczne działanie. Odznaczenie wszystkich oferowanych przedmiotów wyłącza sensory ocen dla tych przedmiotów; wcześniej zapisane przedmioty, które nie są oferowane, pozostają wybrane.

Jeśli EduPage nie oferuje żadnych przedmiotów i nie zapisano jeszcze żadnego wyboru, dialog wyboru przedmiotów pokazuje pole wyboru umożliwiające wyraźne nieutworzenie żadnych sensorów przedmiotów. Pozostawienie go niezaznaczonego zachowuje dynamiczne działanie; wcześniej zapisany wybór pozostaje zachowany.

### Nazwy encji

Domyślne nazwy encji wykorzystują inicjały ucznia, aby pozostały krótkie przy konfiguracji wielu uczniów. Na przykład encje ucznia `Max Example` mają nazwy `[ME] Mathematics`, `[ME] Homework` i `[ME] Timetable`.

Bazowe unikalne identyfikatory pozostają bez zmian. Istniejące identyfikatory encji, odwołania w pulpitach, automatyzacje i nazwy zmienione przez użytkownika są więc zachowywane podczas aktualizacji z wcześniejszej wersji.

## Kalendarze

### Kalendarz lekcji

Otwórz **Kalendarz** na pasku bocznym Home Assistant, aby zobaczyć zaimportowany plan lekcji. Stan encji kalendarza zwykle reprezentuje tylko zdarzenie aktywne w danym momencie lub następne zdarzenie. Pozostałe lekcje nadal są dostępne w kalendarzu.

Odwołane lekcje również są uwzględniane i oznaczane prefiksem `[Canceled]`.

Przykładowa karta pulpitu:

```yaml
type: calendar
entities:
  - calendar.edupage_example_student
initial_view: listWeek
```

Zastąp przykładowy identyfikator encji identyfikatorem kalendarza utworzonego w Twoim systemie.

### Pobieranie zdarzeń kalendarza w automatyzacji

Użyj `calendar.get_events`, gdy automatyzacja potrzebuje więcej niż bieżącego lub następnego zdarzenia:

```yaml
action: calendar.get_events
target:
  entity_id: calendar.edupage_example_student
data:
  duration:
    hours: 24
response_variable: school_agenda
```

Zmienną odpowiedzi można następnie przetwarzać za pomocą akcji wykorzystujących szablony, na przykład w celu ustalenia pierwszej lekcji danego dnia.

Więcej informacji zawiera [dokumentacja kalendarza Home Assistant](https://www.home-assistant.io/integrations/calendar/).

### Kalendarz stołówki

Kalendarz stołówki jest tworzony nawet wtedy, gdy aktualnie nie ma dostępnego jadłospisu. Jeśli szkoła obsługuje tę funkcję i pobieranie stołówki jest włączone, zawiera zdarzenia dotyczące drugich śniadań, obiadów i podwieczorków na najbliższe 14 dni.

Brak jadłospisu lub pusty jadłospis skutkuje więc pustym kalendarzem, a nie pominięciem encji. Nie każda szkoła korzysta z funkcji stołówki EduPage.

### Kalendarz zadań

Kalendarz zadań łączy terminy prac domowych i sprawdziany zwracane przez EduPage. Oba rodzaje wpisów pojawiają się jako zdarzenia całodniowe w odpowiednich dniach. Prace domowe, które EduPage oznacza jako wykonane, pozostają widoczne i otrzymują prefiks `[Completed]`.

Kalendarz jest tworzony nawet wtedy, gdy aktualnie nie ma dostępnych zadań. Jego zawartość zależy od powiadomień zwracanych przez EduPage, dlatego starsze wpisy mogą zniknąć, gdy EduPage przestanie uwzględniać ich powiadomienia.

Przykładowa karta pulpitu:

```yaml
type: calendar
entities:
  - calendar.edupage_assignments_example_student
initial_view: listWeek
```

Pokazana powyżej akcja `calendar.get_events` może być również używana z tą encją do pobierania terminów prac domowych i sprawdzianów na potrzeby automatyzacji.

## Lista prac domowych

Integracja tworzy natywną encję listy zadań Home Assistant dla każdego ucznia, nawet jeśli EduPage nie zwraca obecnie żadnych prac domowych. Jej stan to liczba niewykonanych prac domowych. Każda pozycja może zawierać przedmiot, treść zadania, termin, stan wykonania i autora.

Encja jest dostępna tylko do odczytu, ponieważ API EduPage udostępnia obecnie powiadomienia o pracach domowych, lecz nie zapewnia obsługiwanej metody ich modyfikacji. Pozycje odzwierciedlają powiadomienia dostępne dla integracji, więc starsze zadania mogą zniknąć, gdy EduPage przestanie zwracać ich powiadomienia.

Użyj `todo.get_items`, aby pobrać niewykonane prace domowe w automatyzacji:

```yaml
action: todo.get_items
target:
  entity_id: todo.edupage_homework_example_student
data:
  status:
    - needs_action
response_variable: homework
```

Zastąp przykładowy identyfikator encji identyfikatorem listy zadań utworzonej w Twoim systemie.

## Sensory podsumowania zadań

Cztery sensory udostępniają zwięzłe stany dla pulpitów i automatyzacji:

- **Niewykonane prace domowe** zlicza wszystkie powiadomienia o niewykonanych pracach domowych, również bez terminu.
- **Zaległe prace domowe** zlicza niewykonane prace domowe z terminem wcześniejszym niż dzisiaj.
- **Najbliższy termin pracy domowej** udostępnia najbliższy termin niewykonanej pracy, przypadający dziś lub później. Atrybuty obejmują przedmiot, treść zadania i liczbę pozostałych dni.
- **Nadchodzące sprawdziany** zlicza sprawdziany z datą zaplanowane na dziś lub później.

Wszystkie cztery sensory zachowują ostatni znany stan podczas tymczasowej awarii powiadomień EduPage i udostępniają `data_stale: true`, gdy wartość jest nieaktualna.

Przykładowa karta encji:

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

Zastąp przykładowe identyfikatory encji identyfikatorami sensorów utworzonych w Twoim systemie.

## Sensory ocen

Domyślnie integracja tworzy sensor dla każdego przedmiotu zwróconego przez EduPage. Opisany powyżej wybór przedmiotów pozwala ograniczyć liczbę tych sensorów. Stan każdego sensora to liczba zaimportowanych ocen z danego przedmiotu. Szczegóły ocen są udostępniane jako numerowane atrybuty, na przykład:

```yaml
student:
  id: 12345
  name: Example Student
grade_1_title: Written test
grade_1_grade_n: 2
grade_1_date: "2026-08-20 08:00:00"
grade_1_teacher: Example Teacher
```

W zależności od informacji udostępnionych przez szkołę atrybuty mogą również zawierać maksymalną liczbę punktów, wartości procentowe, średnie klasy i komentarze nauczycieli.

Aby zapewnić wygodny dostęp do najnowszej oceny, każdy sensor przedmiotu udostępnia także następujące atrybuty:

- `latest_grade`
- `latest_grade_title`
- `latest_grade_date`
- `latest_grade_teacher`
- `latest_grade_comment`
- `latest_grade_percent`
- `latest_grade_max_points`
- `latest_grade_class_avg_grade`

Najnowsza ocena jest ustalana na podstawie daty, a nie kolejności zwracanej przez EduPage. Atrybuty opcjonalne są pomijane, gdy szkoła nie udostępnia odpowiednich informacji.

Sprawdź sensor w **Narzędzia deweloperskie → Stany**, aby zobaczyć jego rzeczywisty identyfikator encji i atrybuty.

Przykładowy szablon:

```jinja2
{{ state_attr('sensor.edupage_example_student_mathematics',
              'grade_1_grade_n') }}
```

### Sensory średnich semestralnych

Osobne sensory udostępniają średnią arytmetyczną ocen liczbowych w pierwszym i drugim semestrze. Oceny nieliczbowe są pomijane przy obliczaniu średniej. Atrybuty obejmują:

- `school_year`
- `term`
- `grade_count`
- `grade_average`
- `subject_averages`

Jeśli żadne oceny liczbowe nie są dostępne, sensor zgłasza wartość nieznaną.

### Oceny opisowe

Każdy uczeń ma sensor **Ocen opisowych**. Jego stan to całkowita liczba wpisów zwróconych przez API ocen opisowych EduPage dla bieżącego okresu oceniania. Obejmuje uwagi o zachowaniu, jeśli API je udostępnia. Atrybut `assessments` zawiera do 50 wpisów, zaczynając od najnowszego wpisu z datą, z polami `id`, `text`, `type`, `date`, `subject_id` i `subject`. Wpisy bez daty następują po wpisach z datą. `latest` zawiera pierwszy udostępniony wpis lub `null`, jeśli żaden nie może zostać udostępniony. `latest_with_text` zawiera najnowszy wpis z niepustym komentarzem, nawet jeśli znajduje się poza udostępnioną listą. Komentarze składające się wyłącznie z białych znaków są ignorowane w tym atrybucie. Wpis, który nie mieści się w limicie wielkości atrybutów, nie jest udostępniany. Typy są nieprzetworzonymi wartościami EduPage; nie są interpretowane jako zachowanie pozytywne lub negatywne. Wybór przedmiotów dla sensorów ocen liczbowych nie ukrywa tych ocen opisowych.

Wielkość listy atrybutów również jest ograniczona: `assessments_exposed` i `assessments_truncated` wskazują, jaka część jest udostępniana. Licznik obejmuje wszystkie zwrócone wpisy. Nieudane opcjonalne pobranie danych zachowuje ostatnią znaną liczbę i atrybuty wraz z `data_stale: true`. Jeśli nie ma wcześniejszej wartości, sensor jest niedostępny. API 0.13.0 może zwracać błąd dla kont bez zbioru ocen opisowych i pomija wpisy bez identyfikatora przedmiotu; integracja nie może obecnie udostępnić takich danych. Diagnostyka zawiera wyłącznie stan pobrania i liczbę wpisów, nigdy treść ocen.

Istniejące sensory przedmiotów udostępniają również pasujące wpisy w `text_assessments`, wraz z `text_assessments_count`, `text_assessments_exposed`, `text_assessments_truncated`, `text_assessments_latest` i `text_assessments_latest_with_text`. Atrybuty te nie wpływają na liczbę ani średnią ocen liczbowych. Ich niezależną aktualność wskazuje `text_assessments_data_stale`; zapisane w pamięci podręcznej oceny opisowe są zachowywane podczas tymczasowych błędów pobierania i ponownych uruchomień. Podsumowanie pozostaje dostępne niezależnie od tego, które sensory przedmiotów zostały wybrane.

Przykładowa karta Markdown na pulpicie (zastąp identyfikator encji własnym):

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

## Powiadomienia

Sensor powiadomień zlicza wszystkie typy powiadomień zwracane przez EduPage. Jego atrybut `events` zawiera najnowsze zdarzenia, które mieszczą się bezpiecznie w limicie wielkości atrybutów rejestratora (Recorder) Home Assistant, z dodatkowym bezwzględnym limitem 50 zdarzeń.

```yaml
id: 123456
type: homework
text: Complete exercises 1–5
timestamp: "2026-09-03 10:30:00"
deadline: "2026-09-05"
subject: Mathematics
author: Example Teacher
```

Atrybut `type_counts` zawiera liczbę zdarzeń pogrupowanych według typu.

Atrybut `event_count` zawsze zawiera całkowitą liczbę powiadomień zwróconych przez EduPage. `events_exposed` wskazuje, ile szczegółów zdarzeń uwzględniono w atrybutach sensora, a `events_truncated` sygnalizuje pominięcie dodatkowych zdarzeń w celu zachowania limitu rejestratora.

W celu zachowania zgodności wstecznej integracja udostępnia te same uwzględnione zdarzenia także jako płaskie atrybuty, takie jak `event_1_text`, `event_1_deadline` i `event_1_subject`. Reprezentacje ustrukturyzowana i płaska są ograniczane razem, dzięki czemu zawsze odnoszą się do tego samego zestawu zdarzeń.

Przykładowa karta Markdown:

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

### Używanie zdarzeń EduPage w automatyzacjach

Encja zdarzeń zmienia stan za każdym razem, gdy po uruchomieniu integracji zostanie odebrany nowy obsługiwany wpis z osi czasu EduPage. Istniejące powiadomienia stanowią początkowy punkt odniesienia i nie są ponownie emitowane podczas konfiguracji ani po ponownym uruchomieniu Home Assistant.

Te same typy zdarzeń są dostępne jako wyzwalacze urządzenia w wizualnym edytorze automatyzacji Home Assistant. Wybierz urządzenie EduPage danego ucznia, a następnie wymagany wyzwalacz, np. **Otrzymano nową ocenę** lub **Otrzymano nową pracę domową**. Dane wyzwalacza zawierają te same ustrukturyzowane atrybuty co encja zdarzeń.

Obsługiwane typy zdarzeń Home Assistant to:

- `new_grade`
- `new_homework`
- `new_message`
- `new_exam`
- `timetable_change`
- `arrival_at_school`
- `new_note` (uwaga o zachowaniu: pochwała lub nagana, EduPage „Včielka”)

Przykładowy wyzwalacz automatyzacji:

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

W zależności od zdarzenia atrybuty mogą zawierać identyfikator zdarzenia EduPage, ucznia, przedmiot, autora, znacznik czasu, termin, stan wykonania, oznaczenie gwiazdką i dodatkowe nieprzetworzone dane zdarzenia. Zdarzenie przybycia oznacza jedynie zarejestrowane przybycie; nie stanowi wiarygodnego ciągłego stanu obecności.

Zdarzenia nowych ocen dodatkowo udostępniają ustrukturyzowane informacje o ocenie, jeśli są dostępne, w tym ocenę, wartość procentową, maksymalną liczbę punktów, średnią klasy, tytuł, komentarz i nauczyciela. EduPage używa różnych identyfikatorów dla zdarzeń z osi czasu i ocen; integracja rozpoznaje zarówno bezpośrednie, jak i zagnieżdżone odwołania przed dołączeniem tych atrybutów.

Uwagi o zachowaniu (typ osi czasu EduPage `vcelicka`, pochwały i nagany) nie zawierają dowolnego tekstu. Zdarzenia nowych uwag i sensor powiadomień udostępniają kategorię uwagi jako `note_label` (np. *Nerešpektuje pokyny učiteľa*) oraz nieprzetworzony kod kategorii jako `note_type`; `text` przyjmuje w razie braku tekstu wartość etykiety. W sensorze powiadomień oba pola są również dostępne jako starsze płaskie atrybuty (`event_N_note_label`, `event_N_note_type`) i są pomijane, gdy EduPage ich nie udostępnia.

Ponieważ uwaga o zachowaniu dotyczy konkretnej osoby, a konto rodzica korzysta z jednej osi czasu dla rodzeństwa, zdarzenie `new_note` jest emitowane tylko wtedy, gdy uwagę można wiarygodnie przypisać uczniowi: odbiorca musi odpowiadać uczniowi według identyfikatora osoby lub pełnego imienia i nazwiska (bez rozróżniania wielkości liter i znaków diakrytycznych). Uwagi bez odbiorcy lub skierowane do całej szkoły, klasy, grupy albo w inny sposób niejednoznaczne nie są emitowane jako zdarzenia. Sensor powiadomień nadal wyświetla wszystkie wpisy osi czasu bez zmian.

Obecnie nie ma dedykowanej karty pulpitu EduPage. Zamiast niej można korzystać ze standardowych kart Home Assistant: kalendarza, encji, Markdown i szablonów.

## Sensory zastępstw i dzwonków

Sensor zmian planu lekcji udostępnia zmiany zgłoszone na bieżący dzień. Jego stan to liczba zmian, których szczegóły są zapisane w atrybutach `change_N_*`.

Sensor nieobecnych nauczycieli podaje liczbę nauczycieli nieobecnych danego dnia oraz udostępnia ich nazwiska i identyfikatory osób jako atrybuty.

Sensor następnego dzwonka pokazuje najbliższą dostępną godzinę dzwonka szkolnego oraz informację, czy oznacza on rozpoczęcie lekcji, czy przerwy.

Encje te mogą pozostać puste lub niedostępne, jeśli szkoła nie publikuje odpowiednich danych za pośrednictwem EduPage.

## Usługi

Integracja rejestruje następujące usługi w domenie `homeassistantedupage`:

| Usługa | Przeznaczenie |
| --- | --- |
| `homeassistantedupage.choose_meal` | Wybór zestawu na określony dzień i rodzaj posiłku |
| `homeassistantedupage.sign_off_meal` | Odwołanie wybranego posiłku |
| `homeassistantedupage.rate_meal` | Ocena ilości i jakości posiłku |
| `homeassistantedupage.send_message` | Wysłanie wiadomości do uczniów lub nauczycieli |

Usługi są widoczne jako akcje w edytorach automatyzacji i skryptów Home Assistant.

### Wybór posiłku

```yaml
action: homeassistantedupage.choose_meal
data:
  date: "2026-09-04"
  meal_type: lunch
  number: 2
```

Obsługiwane rodzaje posiłków to `snack`, `lunch` i `afternoon_snack`. Numery zestawów mieszczą się w zakresie od 1 do 8.

### Odwołanie posiłku

```yaml
action: homeassistantedupage.sign_off_meal
data:
  date: "2026-09-04"
  meal_type: lunch
```

### Ocena posiłku

```yaml
action: homeassistantedupage.rate_meal
data:
  date: "2026-09-04"
  meal_type: lunch
  menu_number: "2"
  quantity: 8
  quality: 9
```

Obie oceny korzystają ze skali od 1 do 10. Ocenianie jest możliwe tylko wtedy, gdy EduPage udostępnia obiekt oceny dla danego zestawu.

### Wysłanie wiadomości

```yaml
action: homeassistantedupage.send_message
data:
  recipients:
    - "12345"
    - "Example Teacher"
  body: "Please bring your homework tomorrow."
```

Odbiorców można wskazać za pomocą liczbowego identyfikatora osoby w EduPage lub dokładnego imienia i nazwiska, bez rozróżniania wielkości liter. Nieznani odbiorcy powodują niepowodzenie wywołania usługi, zamiast wysłania wiadomości do niezamierzonej osoby.

### Wybór konta dla usługi

Gdy wczytany jest tylko jeden wpis konfiguracji EduPage, można pominąć `entry_id`. Gdy wczytano kilka wpisów, każde wywołanie usługi musi wskazywać docelowy wpis konfiguracji:

```yaml
action: homeassistantedupage.choose_meal
data:
  entry_id: "01J4EXAMPLEENTRYID"
  date: "2026-09-04"
  meal_type: lunch
  number: 2
```

Nieznany `entry_id` jest odrzucany. Zapobiega to przypadkowemu wykonaniu akcji dotyczącej posiłku lub wiadomości dla innego konta.

## Częstotliwość aktualizacji

Dane EduPage są pobierane z chmury mniej więcej co 30 minut. Dane planu lekcji są pobierane dla skonfigurowanego zakresu (domyślnie 14 dni). Dane stołówki są pobierane na najbliższe 14 dni, gdy pobieranie stołówki jest włączone. Zmiany nie muszą więc być widoczne natychmiast.

### Tymczasowe awarie i nieaktualne dane

Jeśli EduPage lub jeden z jego punktów końcowych danych jest tymczasowo niedostępny, integracja nie zastępuje ostatnich pomyślnie pobranych danych koordynatora pustym wynikiem. Sensory ocen, powiadomień, podsumowania zadań, zastępstw, dzwonków i średnich semestralnych w miarę możliwości zachowują ostatnią znaną wartość i udostępniają `data_stale: true`, aż ich źródło danych zostanie ponownie pomyślnie odświeżone.

Zapobiega to przedstawieniu problemu z połączeniem jako rzeczywistej wartości zero. Home Assistant nadal rejestruje nieudaną aktualizację koordynatora, dzięki czemu awaria jest widoczna w stanie integracji i diagnostyce.

## Rozwiązywanie problemów

### Nie pojawiają się żadne encje

- Uruchom ponownie Home Assistant po zainstalowaniu lub aktualizacji integracji.
- Sprawdź **Ustawienia → System → Dzienniki** pod kątem komunikatów zawierających `homeassistantedupage`.
- Upewnij się, że nazwa użytkownika, hasło i subdomena szkoły są poprawne.
- Sprawdź, czy wybrane konto ma dostęp do danych ucznia w EduPage.

### Uwierzytelnianie dwuskładnikowe nie działa

- Użyj aktualnego kodu z aplikacji wyświetlanego przez EduPage.
- Upewnij się, że Home Assistant może połączyć się z instancją EduPage szkoły.
- Rozpocznij konfigurację ponownie, jeśli żądanie uwierzytelnienia wygasło.

### Home Assistant prosi o ponowne uwierzytelnienie

Zapisana sesja EduPage wygasła lub stała się nieprawidłowa. Wprowadź ponownie hasło i przeprowadź uwierzytelnianie dwuskładnikowe, jeśli jest wymagane. Nowe hasło służy do uzyskania sesji i nie jest zapisywane we wpisie konfiguracji.

### Widoczne jest tylko następne zdarzenie kalendarza

Jest to normalne zachowanie kalendarza Home Assistant. Otwórz panel kalendarza, użyj karty kalendarza lub wywołaj `calendar.get_events`, aby pobrać wszystkie zdarzenia z określonego okresu.

### Sensor przedmiotu nie ma atrybutów ocen

Szkoła może udostępniać przedmiot bez publikowania dla niego ocen. Sensor poinformuje, że oceny nie są jeszcze dostępne.

### Encja stołówki lub zastępstw jest pusta

Szkoła może nie korzystać z danej funkcji EduPage, konto może nie mieć uprawnień do jej odczytu lub aktualnie mogą nie być dostępne żadne odpowiednie dane.

### Pobieranie diagnostyki

Otwórz **Ustawienia → Urządzenia i usługi → EduPage**, wybierz odpowiedni wpis konfiguracji, otwórz jego menu i wybierz **Pobierz diagnostykę**. Raport zawiera wyłącznie dozwolone informacje techniczne, takie jak stan działania, statusy odświeżania i liczniki dla poszczególnych sekcji, nazwy klas wyjątków, typy zdarzeń, statystyki filtrowania uczniów, zakres dostępności pól ocen, zanonimizowane ścieżki danych i statystyki powiązań ocen ze zdarzeniami. Nie zawiera danych logowania, identyfikatorów szkoły ani uczniów, nazwisk, ocen, treści zadań, wiadomości, szczegółów planu lekcji ani opisów posiłków. Komunikaty wyjątków i nieprzetworzone dane EduPage również nie są uwzględniane.

Dołącz plik diagnostyki do zgłoszenia błędu, gdy brakuje danych, filtrowanie uczniów działa w nieoczekiwany sposób albo funkcja działa w jednej szkole, ale nie w innej.

## Prywatność i bezpieczeństwo

- Chroń katalog konfiguracji Home Assistant oraz jego kopie zapasowe.
- Traktuj zapisany identyfikator sesji PHP jak hasło.
- Nie publikuj nazw użytkowników, haseł, identyfikatorów sesji, nazwisk uczniów, ocen, szczegółów planu lekcji ani treści wiadomości.
- Usuń wrażliwe informacje z dzienników debugowania przed dołączeniem ich do publicznego zgłoszenia. Dzienniki debugowania mogą zawierać dane osobowe związane ze szkołą.
- Diagnostyka integracji celowo zawiera wyłącznie dozwolone, zagregowane informacje o dostępnych funkcjach. Sprawdź każdy plik przed jego publicznym udostępnieniem.

Wersja 0.4.0 i nowsze nie zapisują trwale hasła w nowo skonfigurowanych lub ponownie uwierzytelnionych wpisach. Wpisy utworzone przez starsze wersje mogą nadal zawierać wcześniej zapisane hasło, dopóki nie zostaną ponownie uwierzytelnione lub utworzone od nowa.

## Zgłaszanie problemu

Przed otwarciem zgłoszenia:

1. Zaktualizuj integrację do najnowszej wersji.
2. Uruchom ponownie Home Assistant.
3. Sprawdź dzienniki Home Assistant.
4. Przeszukaj [istniejące zgłoszenia](https://github.com/rine77/homeassistantedupage/issues).
5. Pobierz diagnostykę chroniącą prywatność dla wpisu konfiguracji, którego dotyczy problem.

Tworząc zgłoszenie, podaj:

- wersję integracji;
- wersję Home Assistant;
- typ konta EduPage (uczeń, rodzic lub nauczyciel);
- zwięzły opis oczekiwanego i rzeczywistego zachowania;
- istotne komunikaty z dzienników, oczyszczone z danych wrażliwych;
- informację, czy konto korzysta z uwierzytelniania dwuskładnikowego;
- informację, które funkcje EduPage są włączone przez szkołę.

Nigdy nie publikuj danych logowania, identyfikatorów sesji PHP ani danych szkolnych umożliwiających identyfikację osób.

## Współtworzenie projektu

Projekt korzysta z doświadczeń użytkowników z różnych krajów, szkół i typów kont EduPage.

Nie musisz być programistą, aby współtworzyć projekt.

Zachęcamy do:

- Przedstawiania rzeczywistych zastosowań i proponowania funkcji
- Testowania wersji rozwojowych
- Zgłaszania błędów i udostępniania diagnostyki chroniącej prywatność
- Ulepszania dokumentacji
- Tworzenia tłumaczeń
- Wnoszenia zmian w kodzie i testów regresji

Szczególnie zależy nam na opiniach nauczycieli i użytkowników z różnymi konfiguracjami kont EduPage.

Korzystaj z GitHub Discussions do przedstawiania pomysłów i ogólnych opinii, a z GitHub Issues do zgłaszania odtwarzalnych błędów i konkretnych propozycji funkcji.

Każdy pull request powinien dotyczyć jednego tematu i w miarę możliwości zawierać testy zmian zachowania.

- [Plan rozwoju](https://github.com/rine77/homeassistantedupage/discussions/172)
- [Dyskusje](https://github.com/rine77/homeassistantedupage/discussions)
- [Zgłoszenia](https://github.com/rine77/homeassistantedupage/issues)
- [Pull requesty](https://github.com/rine77/homeassistantedupage/pulls)

## Wsparcie

Jeśli uważasz tę integrację za przydatną i chcesz wspierać jej rozwój:

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-yellow?logo=buymeacoffee&logoColor=black)](https://www.buymeacoffee.com/rine77)

## Podziękowania

Dziękujemy wszystkim, którzy wnieśli wkład w kod, testy, tłumaczenia, zgłoszenia i opinie, oraz opiekunom [edupage-api](https://github.com/EdupageAPI/edupage-api).

## Licencja

Szczegółowe informacje znajdują się w [pliku licencji](LICENSE) w repozytorium.