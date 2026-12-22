<!--
Translation: de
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
  <a href="README.pl.md">Polski</a> |
  <b>Deutsch</b>
</p>

EduPage for Home Assistant ist eine inoffizielle benutzerdefinierte Integration für das Schulinformationssystem [EduPage](https://www.edupage.org/). Sie importiert Schuldaten in Home Assistant, damit sie in Kalendern und Dashboards angezeigt oder in Templates, Skripten und Automatisierungen verwendet werden können.

Die Integration basiert auf der Python-Bibliothek [edupage-api](https://github.com/EdupageAPI/edupage-api).

> [!NOTE]
> Die [englische Dokumentation](README.md) ist die maßgebliche Referenz. Übersetzungen können gegenüber der englischen Fassung zeitlich zurückliegen.

> [!IMPORTANT]
> Dieses Projekt ist weder mit EduPage verbunden noch wird es von EduPage unterstützt. Welche Informationen in Home Assistant verfügbar sind, hängt von den durch die Schule aktivierten Funktionen und den Berechtigungen des EduPage-Kontos ab.

## Unterstützte Kontotypen

| Kontotyp | Status |
| --- | --- |
| Schüler | Unterstützt |
| Eltern | Unterstützt |
| Lehrkräfte | In Entwicklung |

Die Unterstützung von Lehrerkonten wird derzeit entwickelt und gemeinsam mit Testern aus der Community validiert. Informationen zum laufenden Pilotprojekt findest du unter [#162](https://github.com/rine77/homeassistantedupage/issues/162) und [#170](https://github.com/rine77/homeassistantedupage/pull/170).

Die Verfügbarkeit von Funktionen hängt von den Kontoberechtigungen, der Schulkonfiguration und den Möglichkeiten der EduPage-API ab.

## Projektstatus und Roadmap

Die Integration wird aktiv gepflegt und entwickelt sich in Richtung einer stabilen Version 1.0.

Unsere aktuellen Entwicklungsprioritäten sind:

- Zuverlässigkeit und Kontoverwaltung
- Unterstützung von Lehrerkonten
- Nutzererfahrung für Schüler und Eltern
- Automatisierungsfreundliche Integration in Home Assistant
- Qualität und Wartbarkeit

Unsere Entwicklungsziele, Freigabekriterien und Community-Diskussionen findest du unter [Road to 1.0 – The Next Chapter](https://github.com/rine77/homeassistantedupage/discussions/172).

Die Roadmap beschreibt Entwicklungsprioritäten und keinen festen Veröffentlichungszeitplan.

<details>
<summary>Inhaltsverzeichnis</summary>

- [Funktionen](#funktionen)
- [Installation](#installation)
- [Konfiguration](#konfiguration)
- [Authentifizierung und erneute Authentifizierung](#authentifizierung-und-erneute-authentifizierung)
- [Entitäten](#entitäten)
- [Kalender](#kalender)
- [Hausaufgabenliste](#hausaufgabenliste)
- [Übersichtssensoren für Aufgaben](#übersichtssensoren-für-aufgaben)
- [Notensensoren](#notensensoren)
- [Textbewertungen](#textbewertungen)
- [Benachrichtigungen](#benachrichtigungen)
- [Vertretungs- und Schulgongsensoren](#vertretungs--und-schulgongsensoren)
- [Aktionen](#aktionen)
- [Aktualisierungsintervall](#aktualisierungsintervall)
- [Fehlerbehebung](#fehlerbehebung)
- [Datenschutz und Sicherheit](#datenschutz-und-sicherheit)
- [Problem melden](#problem-melden)
- [Mitwirken](#mitwirken)
- [Unterstützung](#unterstützung)
- [Danksagung](#danksagung)
- [Lizenz](#lizenz)

</details>

## Funktionen

- Unterrichtskalender mit bevorstehenden und ausgefallenen Unterrichtsstunden
- Mensakalender für Zwischenmahlzeiten, Mittagessen und Nachmittagsimbisse
- Aufgabenkalender für Hausaufgabenfristen und Prüfungen
- Konfigurierbare Notensensoren pro Fach
- Benachrichtigungssensor für alle verfügbaren EduPage-Ereignistypen
- Ereignisentität für automatisierungsfreundliche Ereignisse zu neuen Noten, Hausaufgaben, Nachrichten, Prüfungen, Stundenplanänderungen, Ankunft in der Schule und Verhaltenshinweisen
- Schreibgeschützte Aufgabenliste für Hausaufgaben mit Fristen und Erledigungsstatus
- Übersichtssensoren für offene und überfällige Hausaufgaben, die nächste Frist und bevorstehende Prüfungen
- Strukturierte, größenbegrenzte Benachrichtigungsdaten für Dashboards und Automatisierungen
- Sensoren für Stundenplanänderungen und abwesende Lehrkräfte
- Sensor für den nächsten Schulgong
- Sensoren für den Notendurchschnitt des ersten und zweiten Schulhalbjahres
- Aktionen zum Auswählen, Abbestellen und Bewerten von Mahlzeiten
- Textbewertungen und Verhaltenshinweise aus EduPage
- Aktion zum Versenden von EduPage-Nachrichten
- Mehrere Schüler und EduPage-Konten über separate Konfigurationseinträge
- Moderne Zwei-Faktor-Authentifizierung mit App-Code
- Interaktive erneute Authentifizierung bei Ablauf einer gespeicherten Sitzung
- Tschechische, englische, deutsche, polnische, slowakische und spanische Übersetzungen
- Wiederherstellung der letzten bekannten Sensorzustände nach einem Neustart von Home Assistant oder vorübergehenden EduPage-Ausfällen
- Datenschutzfreundliche Diagnosedaten zur Fehlersuche bei Kontofunktionen, partiellen Datenfehlern, Schülerfilterung, Aufgaben und Notenmetadaten

## Installation

Die aktuelle Version benötigt Home Assistant 2025.1.4 oder neuer. Version 0.8.0 und neuer setzten bereits Home Assistant 2023.11.0 voraus, da die Integration eine native To-do-Entität bereitstellt.

### HACS

1. Öffne **HACS** in Home Assistant.
2. Wähle **Integrationen**.
3. Suche nach **EduPage** oder **homeassistantedupage**.
4. Installiere die Integration.
5. Starte Home Assistant neu, wenn du dazu aufgefordert wirst.

### Manuelle Installation

1. Lade dieses Repository herunter.
2. Kopiere `custom_components/homeassistantedupage` in das Verzeichnis `custom_components` deiner Home-Assistant-Konfiguration.
3. Starte Home Assistant neu.

Die resultierende Verzeichnisstruktur sollte so aussehen:

```text
config/
└── custom_components/
    └── homeassistantedupage/
        ├── __init__.py
        ├── manifest.json
        └── ...
```

## Konfiguration

Die folgenden Anweisungen gelten für unterstützte Schüler- und Elternkonten. Die Unterstützung von Lehrerkonten ist noch nicht allgemein verfügbar.

1. Öffne **Einstellungen → Geräte & Dienste** in Home Assistant.
2. Wähle **Integration hinzufügen**.
3. Suche nach **EduPage**.
4. Gib den EduPage-Benutzernamen, das Passwort und die Subdomain der Schule ein.
5. Führe die Zwei-Faktor-Authentifizierung durch, wenn du dazu aufgefordert wirst.
6. Wähle den Schüler aus, dessen Daten importiert werden sollen.

Bei einer Schul-URL wie `https://example.edupage.org` gibst du `example` als Subdomain ein.

Erstelle für jeden Schüler, dessen Daten du bereitstellen möchtest, einen separaten Konfigurationseintrag. Dies gilt auch, wenn ein Konto mehrere Schüler enthält oder mehrere EduPage-Konten dieselbe Schul-Domain verwenden.

## Authentifizierung und erneute Authentifizierung

Die Integration unterstützt das moderne Zwei-Faktor-Authentifizierungsverfahren von EduPage mit App-Code. Im normalen Betrieb verwendet Home Assistant die gespeicherte PHP-Sitzung erneut und fordert nicht bei jeder Aktualisierung einen neuen Zwei-Faktor-Code an.

Ab Version 0.4.0 speichern neu konfigurierte und erneut authentifizierte Einträge das EduPage-Passwort nicht mehr. Gespeichert werden der Benutzername, die Subdomain, der ausgewählte Schüler und die für die regelmäßige Abfrage erforderliche PHP-Session-ID. Wenn die Sitzung abläuft oder ungültig wird, startet Home Assistant eine erneute Authentifizierung und fragt das Passwort erneut ab.

Die PHP-Session-ID gewährt Zugriff auf die EduPage-Sitzung und muss als sensibles Datum behandelt werden.

## Entitäten

Die genauen Entitäts-IDs werden von Home Assistant vergeben und können von den Beispielen in diesem Dokument abweichen.

| Entität | Zustand | Details |
| --- | --- | --- |
| Unterrichtskalender | Aktuelle oder nächste Stunde | Stundenplan und ausgefallene Stunden als Kalenderereignisse |
| Mensakalender | Aktuelle oder nächste Mahlzeit | Zwischenmahlzeiten, Mittagessen und Nachmittagsimbisse |
| Aufgabenkalender | Aktuelle oder nächste Aufgabe | Hausaufgabenfristen und Prüfungen als ganztägige Ereignisse |
| Fachsensor | Anzahl der Noten | Notendetails in Attributen |
| Textbewertungssensor | Anzahl der Textbewertungen | Textbewertungen und verfügbare Verhaltenshinweise |
| Benachrichtigungssensor | Anzahl der Benachrichtigungen | Strukturierte Ereignisse, Ereigniszähler und bisherige flache Attribute |
| Ereignisentität | Zeitstempel des letzten unterstützten Ereignisses | Neue Noten, Hausaufgaben, Nachrichten, Prüfungen, Stundenplanänderungen, Ankunft und Verhaltenshinweise |
| Hausaufgabenliste | Anzahl unerledigter Hausaufgaben | Native schreibgeschützte To-do-Einträge mit Fristen und Erledigungsstatus |
| Sensor für offene Hausaufgaben | Anzahl unerledigter Hausaufgaben | Enthält Aufgaben mit und ohne Datum |
| Sensor für überfällige Hausaufgaben | Anzahl überfälliger Hausaufgaben | Unerledigte Hausaufgaben mit einer Frist vor dem heutigen Tag |
| Sensor für die nächste Hausaufgabenfrist | Datum der nächsten Frist | Fach, Aufgabentext und verbleibende Tage als Attribute |
| Sensor für bevorstehende Prüfungen | Anzahl bevorstehender Prüfungen | Datierte Prüfungen, die für heute oder später geplant sind |
| Sensor für Stundenplanänderungen | Anzahl heutiger Änderungen | Betroffene Klasse, Stunde, Titel und Aktion |
| Sensor für abwesende Lehrkräfte | Anzahl heute abwesender Lehrkräfte | Namen und Personen-IDs der Lehrkräfte |
| Sensor für den nächsten Schulgong | Zeitpunkt des nächsten Gongs | Art und Zeitpunkt des Gongs |
| Sensor für den Durchschnitt des ersten Halbjahres | Numerischer Notendurchschnitt | Notenanzahl und Durchschnitte je Fach |
| Sensor für den Durchschnitt des zweiten Halbjahres | Numerischer Notendurchschnitt | Notenanzahl und Durchschnitte je Fach |

Nach der Einrichtung kann eine große Anzahl von Entitäten normal sein, da EduPage alle von der Schule angebotenen Fächer zurückgeben kann, auch solche, die der ausgewählte Schüler nicht belegt, sowie klassenähnliche Einträge. Öffne **Einstellungen → Geräte & Dienste → EduPage → Konfigurieren**, um Optionen zu ändern. Der Dialog bietet **Allgemeine Einstellungen** für den Stundenplan-Horizont (`timetable_days`, 1-28 Tage, Standard 14) und den Mensaabruf (`fetch_canteen`, standardmäßig aktiv) sowie **Fächerauswahl** für die Fächer, für die Notensensoren erstellt werden sollen. Änderungen an den allgemeinen Einstellungen lassen die Fächerauswahl unverändert, und die Fächerauswahl steuert ausschließlich die fachbezogenen Sensoren. Die allgemeinen Einstellungen wirken auf den Stundenplan- und den Mensakalender. Ist der Mensaabruf deaktiviert, werden alle Mensa-Anfragen übersprungen; der Mensakalender bleibt vorhanden, aber leer.

Die **Fächerauswahl** zeigt die Fächer, die beim Öffnen des Dialogs verfügbar waren, und hält diese Liste während des geöffneten Dialogs fest, sodass eine Aktualisierung im Hintergrund keine gespeicherte Auswahl verlieren kann. Zuvor ausgewählte Fächer, die gerade fehlen, bleiben gespeichert, und Abwahlen gelten für die angebotenen Fächer. Bestehende Installationen stellen weiterhin alle zurückgegebenen Fächer bereit, bis ausdrücklich eine Auswahl gespeichert wurde; das Speichern der vorausgewählten Standardauswahl erhält dieses dynamische Verhalten. Werden alle angebotenen Fächer abgewählt, werden die Notensensoren für diese Fächer deaktiviert; zuvor gespeicherte Fächer, die nicht angeboten werden, bleiben ausgewählt.

Bietet EduPage gar keine Fächer an und wurde noch keine Auswahl gespeichert, zeigt der Fächerauswahl-Dialog ein Kontrollkästchen, um ausdrücklich keine Fachsensoren anzulegen. Bleibt es unmarkiert, gilt weiterhin das dynamische Verhalten; eine zuvor gespeicherte Auswahl bleibt erhalten.

### Entitätsnamen

Die Standardnamen der Entitäten verwenden die Initialen des Schülers, damit sie auch bei mehreren konfigurierten Schülern kompakt bleiben. Beispielsweise heißen die Entitäten für `Max Example` dann `[ME] Mathematics`, `[ME] Homework` und `[ME] Timetable`.

Die zugrunde liegenden eindeutigen IDs bleiben unverändert. Bestehende Entitäts-IDs, Dashboard-Referenzen, Automatisierungen und vom Nutzer angepasste Namen bleiben daher beim Upgrade von einer früheren Version erhalten.

## Kalender

### Unterrichtskalender

Öffne **Kalender** in der Home-Assistant-Seitenleiste, um den importierten Stundenplan anzuzeigen. Der Zustand einer Kalenderentität repräsentiert normalerweise nur das gerade aktive oder nächste Ereignis. Weitere Stunden sind weiterhin im Kalender verfügbar.

Ausgefallene Unterrichtsstunden sind enthalten und mit dem Präfix `[Canceled]` gekennzeichnet.

Beispiel einer Dashboard-Karte:

```yaml
type: calendar
entities:
  - calendar.edupage_example_student
initial_view: listWeek
```

Ersetze die beispielhafte Entitäts-ID durch die auf deinem System erstellte Kalenderentität.

### Kalenderereignisse in einer Automatisierung abrufen

Verwende `calendar.get_events`, wenn eine Automatisierung mehr als das aktuelle oder nächste Ereignis benötigt:

```yaml
action: calendar.get_events
target:
  entity_id: calendar.edupage_example_student
data:
  duration:
    hours: 24
response_variable: school_agenda
```

Die Antwortvariable kann anschließend durch Template-Aktionen verarbeitet werden, beispielsweise um die erste Unterrichtsstunde des Tages zu ermitteln.

Weitere Informationen findest du in der [Kalenderdokumentation von Home Assistant](https://www.home-assistant.io/integrations/calendar/).

### Mensakalender

Der Mensakalender wird auch dann erstellt, wenn derzeit kein Speiseplan verfügbar ist. Sofern die Schule dies unterstützt und der Mensaabruf aktiviert ist, enthält er Zwischenmahlzeiten, Mittagessen und Nachmittagsimbisse für die nächsten 14 Tage.

Ein fehlender oder leerer Speiseplan führt daher zu einem leeren Kalender und nicht dazu, dass die Entität weggelassen wird. Nicht jede Schule nutzt die Mensafunktion von EduPage.

### Aufgabenkalender

Der Aufgabenkalender kombiniert von EduPage gelieferte Hausaufgabenfristen und Prüfungen. Beide erscheinen am jeweiligen Datum als ganztägige Ereignisse. Hausaufgaben, die EduPage als erledigt meldet, bleiben sichtbar und sind mit dem Präfix `[Completed]` gekennzeichnet.

Der Kalender wird auch dann erstellt, wenn derzeit keine Aufgabe verfügbar ist. Sein Inhalt hängt von den durch EduPage zurückgegebenen Benachrichtigungen ab. Ältere Einträge können daher verschwinden, wenn EduPage deren Benachrichtigungen nicht mehr liefert.

Beispiel einer Dashboard-Karte:

```yaml
type: calendar
entities:
  - calendar.edupage_assignments_example_student
initial_view: listWeek
```

Die oben gezeigte Aktion `calendar.get_events` kann auch mit dieser Entität verwendet werden, um Hausaufgabenfristen und Prüfungen für Automatisierungen abzurufen.

## Hausaufgabenliste

Die Integration erstellt für jeden Schüler eine native Home-Assistant-To-do-Entität, auch wenn EduPage derzeit keine Hausaufgaben liefert. Ihr Zustand entspricht der Anzahl unerledigter Hausaufgaben. Jeder Eintrag kann Fach, Aufgabentext, Frist, Erledigungsstatus und Autor enthalten.

Die Entität ist schreibgeschützt, da die EduPage-API derzeit Hausaufgabenbenachrichtigungen bereitstellt, aber keine unterstützte Methode zum Ändern von Hausaufgaben bietet. Ihre Einträge spiegeln die der Integration verfügbaren Hausaufgabenbenachrichtigungen wider. Ältere Aufgaben können daher verschwinden, wenn EduPage deren Benachrichtigungen nicht mehr zurückgibt.

Verwende `todo.get_items`, um unerledigte Hausaufgaben in einer Automatisierung abzurufen:

```yaml
action: todo.get_items
target:
  entity_id: todo.edupage_homework_example_student
data:
  status:
    - needs_action
response_variable: homework
```

Ersetze die beispielhafte Entitäts-ID durch die auf deinem System erstellte To-do-Entität.

## Übersichtssensoren für Aufgaben

Vier Sensoren stellen kompakte Zustände für Dashboards und Automatisierungen bereit:

- **Offene Hausaufgaben** zählt alle Benachrichtigungen über unerledigte Hausaufgaben, einschließlich Aufgaben ohne Frist.
- **Überfällige Hausaufgaben** zählt unerledigte Hausaufgaben mit einer Frist vor heute.
- **Nächste Hausaufgabenfrist** stellt die nächstgelegene Frist einer unerledigten Aufgabe ab heute bereit. Die Attribute enthalten Fach, Aufgabentext und die Anzahl der verbleibenden Tage.
- **Bevorstehende Prüfungen** zählt datierte Prüfungen, die für heute oder später geplant sind.

Alle vier Sensoren behalten bei einem vorübergehenden Ausfall der EduPage-Benachrichtigungen ihren letzten bekannten Zustand und stellen `data_stale: true` bereit, solange der Wert nicht aktuell ist.

Beispiel einer Entitäten-Karte:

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

Ersetze die beispielhaften Entitäts-IDs durch die auf deinem System erstellten Sensoren.

## Notensensoren

Standardmäßig erstellt die Integration für jedes von EduPage zurückgegebene Fach einen Sensor. Mit der oben beschriebenen Fächerauswahl lässt sich die Anzahl dieser Sensoren begrenzen. Der Zustand eines Sensors entspricht der Anzahl der importierten Noten des jeweiligen Fachs. Notendetails werden als nummerierte Attribute bereitgestellt, zum Beispiel:

```yaml
student:
  id: 12345
  name: Example Student
grade_1_title: Written test
grade_1_grade_n: 2
grade_1_date: "2026-08-20 08:00:00"
grade_1_teacher: Example Teacher
```

Abhängig von den durch die Schule gelieferten Informationen können die Attribute auch maximal erreichbare Punkte, Prozentwerte, Klassendurchschnitte und Lehrerkommentare enthalten.

Für einen einfachen Zugriff auf die jüngste Note stellt jeder Fachsensor zusätzlich die folgenden Attribute bereit:

- `latest_grade`
- `latest_grade_title`
- `latest_grade_date`
- `latest_grade_teacher`
- `latest_grade_comment`
- `latest_grade_percent`
- `latest_grade_max_points`
- `latest_grade_class_avg_grade`

Die jüngste Note wird anhand ihres Datums ermittelt, nicht anhand der Reihenfolge, in der EduPage die Noten zurückgibt. Optionale Attribute werden weggelassen, wenn die Schule die entsprechenden Informationen nicht bereitstellt.

Sieh dir den Sensor unter **Entwicklerwerkzeuge → Zustände** an, um seine tatsächliche Entitäts-ID und Attribute zu ermitteln.

Beispiel eines Templates:

```jinja2
{{ state_attr('sensor.edupage_example_student_mathematics',
              'grade_1_grade_n') }}
```

### Sensoren für Halbjahresdurchschnitte

Separate Sensoren stellen den arithmetischen Durchschnitt der numerischen Noten für das erste und zweite Halbjahr bereit. Nichtnumerische Noten werden bei der Durchschnittsberechnung ignoriert. Zu ihren Attributen gehören:

- `school_year`
- `term`
- `grade_count`
- `grade_average`
- `subject_averages`

Sind keine numerischen Noten verfügbar, meldet der Sensor einen unbekannten Wert.

### Textbewertungen

Jeder Schüler hat einen Sensor für **Textbewertungen**. Sein Zustand entspricht der Gesamtanzahl der Einträge, die die Textnoten-API von EduPage für den aktuellen Bewertungszeitraum zurückgibt. Er umfasst Verhaltenshinweise, sofern die API sie liefert. Das Attribut `assessments` enthält bis zu 50 Einträge, beginnend mit dem jüngsten datierten Eintrag, mit `id`, `text`, `type`, `date`, `subject_id` und `subject`. Undatierte Einträge folgen auf datierte Einträge. `latest` enthält den ersten bereitgestellten Eintrag oder `null`, wenn keiner bereitgestellt werden kann. `latest_with_text` enthält den jüngsten Eintrag mit einem nicht leeren Kommentar, auch wenn er außerhalb der bereitgestellten Liste liegt. Kommentare, die nur aus Leerraum bestehen, werden für dieses Attribut ignoriert. Ein Eintrag, der das Größenbudget der Attribute überschreitet, wird nicht bereitgestellt. Die Typen entsprechen den unveränderten EduPage-Werten; eine Interpretation als positives oder negatives Verhalten findet nicht statt. Die Fächerauswahl für numerische Notensensoren blendet diese Bewertungen nicht aus.

Die Attributliste ist auch in ihrer Größe begrenzt: `assessments_exposed` und `assessments_truncated` zeigen an, wie viel bereitgestellt wird. Der Zähler umfasst sämtliche zurückgegebenen Einträge. Schlägt eine optionale Abfrage fehl, bleiben der letzte bekannte Zähler und die Attribute mit `data_stale: true` erhalten. Ohne vorherigen Wert ist der Sensor nicht verfügbar. API 0.13.0 kann bei Konten ohne Textnotensammlung fehlschlagen und überspringt Einträge ohne Fach-ID; solche Daten können derzeit nicht von dieser Integration bereitgestellt werden. Die Diagnosedaten enthalten lediglich den Abfragestatus und die Anzahl, niemals die Bewertungsinhalte.

Bestehende Fachsensoren stellen passende Einträge zusätzlich unter `text_assessments` bereit, zusammen mit `text_assessments_count`, `text_assessments_exposed`, `text_assessments_truncated`, `text_assessments_latest` und `text_assessments_latest_with_text`. Diese Attribute beeinflussen weder die Anzahl noch den Durchschnitt numerischer Noten. Ihre unabhängige Aktualität wird durch `text_assessments_data_stale` angezeigt; zwischengespeicherte Textbewertungen bleiben bei vorübergehenden Abfragefehlern und Neustarts erhalten. Die Übersicht bleibt unabhängig davon verfügbar, welche Fachsensoren ausgewählt sind.

Beispiel einer Markdown-Dashboard-Karte (ersetze die Entitäts-ID durch deine eigene):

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

## Benachrichtigungen

Der Benachrichtigungssensor zählt alle von EduPage zurückgegebenen Benachrichtigungstypen. Sein Attribut `events` enthält die jüngsten Ereignisse, die sicher innerhalb der Größenbeschränkung für Recorder-Attribute in Home Assistant liegen, mit einer zusätzlichen festen Obergrenze von 50 Ereignissen.

```yaml
id: 123456
type: homework
text: Complete exercises 1–5
timestamp: "2026-09-03 10:30:00"
deadline: "2026-09-05"
subject: Mathematics
author: Example Teacher
```

Das Attribut `type_counts` enthält die Anzahl der Ereignisse gruppiert nach Typ.

Das Attribut `event_count` enthält stets die Gesamtanzahl der durch EduPage zurückgegebenen Benachrichtigungen. `events_exposed` gibt an, wie viele Ereignisdetails in den Sensorattributen enthalten sind, während `events_truncated` anzeigt, dass weitere Ereignisse weggelassen wurden, um unterhalb der Recorder-Grenze zu bleiben.

Aus Gründen der Abwärtskompatibilität stellt die Integration dieselben enthaltenen Ereignisse auch als flache Attribute wie `event_1_text`, `event_1_deadline` und `event_1_subject` bereit. Die strukturierte und die flache Darstellung werden gemeinsam gekürzt, sodass sie sich stets auf dieselbe Menge von Ereignissen beziehen.

Beispiel einer Markdown-Karte:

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

### EduPage-Ereignisse in Automatisierungen verwenden

Die Ereignisentität ändert ihren Zustand, sobald nach dem Start der Integration ein neuer unterstützter EduPage-Timeline-Eintrag empfangen wird. Bestehende Benachrichtigungen bilden den Anfangsbestand und werden während der Einrichtung oder nach einem Neustart von Home Assistant nicht erneut ausgelöst.

Dieselben Ereignistypen stehen im visuellen Automatisierungseditor von Home Assistant als Geräteauslöser zur Verfügung. Wähle das EduPage-Gerät des Schülers und anschließend den benötigten Auslöser, etwa **Eine neue Note wurde empfangen** oder **Neue Hausaufgaben wurden empfangen**. Die Auslöserdaten enthalten dieselben strukturierten Attribute wie die Ereignisentität.

Unterstützte Home-Assistant-Ereignistypen sind:

- `new_grade`
- `new_homework`
- `new_message`
- `new_exam`
- `timetable_change`
- `arrival_at_school`
- `new_note` (Verhaltenshinweis: Lob oder Tadel, EduPage „Včielka“)

Beispiel eines Automatisierungsauslösers:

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

Abhängig vom Ereignis können die Attribute die EduPage-Ereignis-ID, Schüler, Fach, Autor, Zeitstempel, Frist, Erledigungsstatus, Markierungsstatus und unverarbeitete zusätzliche Ereignisdaten enthalten. Ein Ankunftsereignis stellt lediglich eine erfasste Ankunft dar; es ist kein zuverlässiger kontinuierlicher Anwesenheitsstatus.

Ereignisse zu neuen Noten stellen zusätzlich strukturierte Noteninformationen bereit, sofern diese verfügbar sind, einschließlich Note, Prozentwert, maximaler Punktzahl, Klassendurchschnitt, Titel, Kommentar und Lehrkraft. EduPage verwendet unterschiedliche IDs für Timeline-Ereignisse und Noten; die Integration löst sowohl direkte als auch verschachtelte Referenzen auf, bevor sie diese Attribute hinzufügt.

Verhaltenshinweise (EduPage-Timeline-Typ `vcelicka`, Lob und Tadel) enthalten keinen Freitext. Ereignisse zu neuen Verhaltenshinweisen und der Benachrichtigungssensor stellen die Hinweiskategorie als `note_label` (zum Beispiel *Nerešpektuje pokyny učiteľa*) und den unveränderten Kategoriecode als `note_type` bereit; `text` verwendet ersatzweise die Kategorienbezeichnung. Im Benachrichtigungssensor sind beide Felder auch als bisherige flache Attribute (`event_N_note_label`, `event_N_note_type`) verfügbar und werden weggelassen, wenn EduPage sie nicht liefert.

Da ein Verhaltenshinweis personenbezogen ist und ein Elternkonto eine gemeinsame Timeline für Geschwister verwendet, wird ein `new_note`-Ereignis nur ausgelöst, wenn der Hinweis dem Schüler zuverlässig zugeordnet werden kann: Der Empfänger muss anhand der Personen-ID oder des vollständigen Namens (ohne Berücksichtigung von Groß-/Kleinschreibung und Akzenten) mit dem Schüler übereinstimmen. Hinweise mit fehlendem, schulweitem, klassenbezogenem, gruppenbezogenem oder anderweitig mehrdeutigem Empfänger werden nicht als Ereignisse ausgelöst. Der Benachrichtigungssensor listet weiterhin unverändert sämtliche Timeline-Einträge auf.

Derzeit gibt es keine eigene EduPage-Dashboard-Karte. Stattdessen können die Standard-Kalender-, Entitäten-, Markdown- und Template-Karten von Home Assistant verwendet werden.

## Vertretungs- und Schulgongsensoren

Der Sensor für Stundenplanänderungen stellt die für den aktuellen Tag gemeldeten Änderungen bereit. Sein Zustand entspricht der Anzahl der Änderungen; Details werden in `change_N_*`-Attributen gespeichert.

Der Sensor für abwesende Lehrkräfte meldet die Anzahl der am aktuellen Tag abwesenden Lehrkräfte und stellt deren Namen und Personen-IDs als Attribute bereit.

Der Sensor für den nächsten Schulgong zeigt den nächsten verfügbaren Gongzeitpunkt an und gibt an, ob dieser eine Unterrichtsstunde oder eine Pause ankündigt.

Diese Entitäten können leer oder nicht verfügbar bleiben, wenn die Schule die entsprechenden Daten nicht über EduPage veröffentlicht.

## Aktionen

Die Integration registriert die folgenden Dienste unter der Domain `homeassistantedupage`:

| Dienst | Zweck |
| --- | --- |
| `homeassistantedupage.choose_meal` | Ein Menü für ein bestimmtes Datum und eine Mahlzeitenart auswählen |
| `homeassistantedupage.sign_off_meal` | Die gewählte Mahlzeit abbestellen |
| `homeassistantedupage.rate_meal` | Menge und Qualität einer Mahlzeit bewerten |
| `homeassistantedupage.send_message` | Eine Nachricht an Schüler oder Lehrkräfte senden |

Die Dienste erscheinen in den Automatisierungs- und Skripteditoren von Home Assistant als Aktionen.

### Mahlzeit auswählen

```yaml
action: homeassistantedupage.choose_meal
data:
  date: "2026-09-04"
  meal_type: lunch
  number: 2
```

Unterstützte Mahlzeitenarten sind `snack`, `lunch` und `afternoon_snack`. Die Menünummern reichen von 1 bis 8.

### Mahlzeit abbestellen

```yaml
action: homeassistantedupage.sign_off_meal
data:
  date: "2026-09-04"
  meal_type: lunch
```

### Mahlzeit bewerten

```yaml
action: homeassistantedupage.rate_meal
data:
  date: "2026-09-04"
  meal_type: lunch
  menu_number: "2"
  quantity: 8
  quality: 9
```

Beide Bewertungen verwenden eine Skala von 1 bis 10. Eine Bewertung ist nur möglich, wenn EduPage für das jeweilige Menü ein Bewertungsobjekt liefert.

### Nachricht senden

```yaml
action: homeassistantedupage.send_message
data:
  recipients:
    - "12345"
    - "Example Teacher"
  body: "Please bring your homework tomorrow."
```

Empfänger können durch eine numerische EduPage-Personen-ID oder einen exakten Namen angegeben werden, wobei Groß- und Kleinschreibung ignoriert werden. Unbekannte Empfänger führen dazu, dass der Dienstaufruf fehlschlägt, anstatt die Nachricht an eine unbeabsichtigte Person zu senden.

### Konto für einen Dienst auswählen

Wenn nur ein EduPage-Konfigurationseintrag geladen ist, kann `entry_id` weggelassen werden. Sind mehrere Einträge geladen, muss bei jedem Dienstaufruf der Ziel-Konfigurationseintrag angegeben werden:

```yaml
action: homeassistantedupage.choose_meal
data:
  entry_id: "01J4EXAMPLEENTRYID"
  date: "2026-09-04"
  meal_type: lunch
  number: 2
```

Eine unbekannte `entry_id` wird abgelehnt. Dadurch wird verhindert, dass eine Mahlzeiten- oder Nachrichtenaktion versehentlich für ein anderes Konto ausgeführt wird.

## Aktualisierungsintervall

EduPage-Daten werden ungefähr alle 30 Minuten aus der Cloud abgerufen. Stundenplandaten werden für den konfigurierten Horizont angefordert (standardmäßig 14 Tage). Mensadaten werden für die nächsten 14 Tage angefordert, wenn der Mensaabruf aktiviert ist. Änderungen sind daher nicht unbedingt sofort sichtbar.

### Vorübergehende Ausfälle und veraltete Daten

Wenn EduPage oder einer seiner Datenendpunkte vorübergehend nicht verfügbar ist, ersetzt die Integration die letzten erfolgreich abgerufenen Koordinatordaten nicht durch ein leeres Ergebnis. Noten-, Benachrichtigungs-, Aufgabenübersichts-, Vertretungs-, Gong- und Halbjahresdurchschnittssensoren behalten nach Möglichkeit ihren letzten bekannten Wert und stellen `data_stale: true` bereit, bis ihre Datenquelle wieder erfolgreich aktualisiert wird.

Dadurch wird verhindert, dass ein Verbindungsproblem als tatsächlicher Wert null erscheint. Home Assistant erfasst weiterhin die fehlgeschlagene Aktualisierung des Koordinators, sodass der Ausfall im Integrationsstatus und in den Diagnosedaten sichtbar bleibt.

## Fehlerbehebung

### Es werden keine Entitäten angezeigt

- Starte Home Assistant nach der Installation oder Aktualisierung der Integration neu.
- Prüfe unter **Einstellungen → System → Protokolle**, ob Meldungen mit `homeassistantedupage` vorhanden sind.
- Vergewissere dich, dass Benutzername, Passwort und Schul-Subdomain korrekt sind.
- Prüfe, ob das ausgewählte Konto in EduPage Zugriff auf Schülerdaten hat.

### Zwei-Faktor-Authentifizierung schlägt fehl

- Verwende den aktuellen von EduPage angezeigten App-Code.
- Stelle sicher, dass Home Assistant die EduPage-Instanz der Schule erreichen kann.
- Starte die Konfiguration erneut, falls die Authentifizierungsanfrage abgelaufen ist.

### Home Assistant fordert eine erneute Authentifizierung an

Die gespeicherte EduPage-Sitzung ist abgelaufen oder ungültig geworden. Gib das Passwort erneut ein und führe bei Bedarf die Zwei-Faktor-Authentifizierung durch. Das neue Passwort wird zum Abrufen einer Sitzung verwendet und nicht im Konfigurationseintrag gespeichert.

### Nur das nächste Kalenderereignis ist sichtbar

Das ist normales Kalenderverhalten in Home Assistant. Öffne die Kalenderansicht, verwende eine Kalenderkarte oder rufe mit `calendar.get_events` alle Ereignisse eines Zeitraums ab.

### Ein Fachsensor enthält keine Notenattribute

Die Schule kann das Fach bereitstellen, ohne dafür Noten zu veröffentlichen. Der Sensor meldet, dass noch keine Noten verfügbar sind.

### Eine Mensa- oder Vertretungsentität ist leer

Die Schule nutzt möglicherweise die entsprechende EduPage-Funktion nicht, das Konto hat eventuell keine Zugriffsberechtigung, oder derzeit sind keine relevanten Daten verfügbar.

### Diagnosedaten herunterladen

Öffne **Einstellungen → Geräte & Dienste → EduPage**, wähle den betreffenden Konfigurationseintrag, öffne dessen Menü und wähle **Diagnosedaten herunterladen**. Der Bericht enthält ausschließlich ausdrücklich zugelassene technische Informationen wie Betriebszustand, Aktualisierungsstatus und Zähler pro Datenbereich, Ausnahmeklassennamen, Ereignistypen, Statistiken zur Schülerfilterung, Abdeckung von Notenfeldern, anonymisierte Datenpfade und Statistiken zur Verknüpfung von Noten und Ereignissen. Er enthält keine Zugangsdaten, Schul- oder Schülerkennungen, Namen, Noten, Aufgabentexte, Nachrichten, Stundenplandetails oder Mahlzeitenbeschreibungen. Fehlermeldungen von Ausnahmen und unverarbeitete EduPage-Daten sind ebenfalls nicht enthalten.

Hänge die Diagnosedatei an einen Fehlerbericht an, wenn Daten fehlen, die Schülerfilterung sich unerwartet verhält oder eine Funktion an einer Schule funktioniert, an einer anderen aber nicht.

## Datenschutz und Sicherheit

- Schütze das Home-Assistant-Konfigurationsverzeichnis und dessen Backups.
- Behandle die gespeicherte PHP-Session-ID wie ein Passwort.
- Veröffentliche keine Benutzernamen, Passwörter, Session-IDs, Schülernamen, Noten, Stundenplandetails oder Nachrichteninhalte.
- Bereinige Debug-Protokolle, bevor du sie an ein öffentliches Issue anhängst. Debug-Protokolle können personenbezogene Schuldaten enthalten.
- Die Diagnosedaten der Integration sind bewusst auf ausdrücklich zugelassene Informationen beschränkt und enthalten nur aggregierte Informationen zu den verfügbaren Funktionen. Prüfe jede Datei, bevor du sie öffentlich teilst.

Version 0.4.0 und neuer speichern das Passwort nicht dauerhaft für neu konfigurierte oder erneut authentifizierte Einträge. Einträge aus älteren Versionen können weiterhin ein zuvor gespeichertes Passwort enthalten, bis sie erneut authentifiziert oder neu erstellt werden.

## Problem melden

Bevor du ein Issue eröffnest:

1. Aktualisiere die Integration auf die neueste Version.
2. Starte Home Assistant neu.
3. Prüfe die Home-Assistant-Protokolle.
4. Durchsuche die [bestehenden Issues](https://github.com/rine77/homeassistantedupage/issues).
5. Lade die datenschutzfreundlichen Diagnosedaten für den betroffenen Konfigurationseintrag herunter.

Gib beim Erstellen eines Issues Folgendes an:

- die Integrationsversion;
- die Home-Assistant-Version;
- den EduPage-Kontotyp (Schüler, Eltern oder Lehrkraft);
- eine kurze Beschreibung des erwarteten und tatsächlichen Verhaltens;
- relevante, bereinigte Protokollmeldungen;
- ob das Konto Zwei-Faktor-Authentifizierung verwendet;
- welche EduPage-Funktionen von der Schule aktiviert sind.

Veröffentliche niemals Zugangsdaten, PHP-Session-IDs oder personenbezogene Schuldaten.

## Mitwirken

Dieses Projekt profitiert von Nutzern aus unterschiedlichen Ländern, Schulen und mit verschiedenen EduPage-Kontotypen.

Du musst kein Entwickler sein, um mitzuwirken.

Wir freuen uns über:

- Anwendungsfälle aus dem Alltag und Funktionsvorschläge
- Tests von Entwicklungsversionen
- Fehlerberichte und datenschutzfreundliche Diagnosedaten
- Verbesserungen der Dokumentation
- Übersetzungen
- Codebeiträge und Regressionstests

Besonders interessieren uns Rückmeldungen von Lehrkräften und Nutzern mit unterschiedlichen EduPage-Kontokonfigurationen.

Bitte nutze GitHub Discussions für Ideen und allgemeine Rückmeldungen sowie GitHub Issues für reproduzierbare Fehler und konkrete Funktionswünsche.

Beschränke Pull Requests auf jeweils ein Thema und füge nach Möglichkeit Tests für Verhaltensänderungen hinzu.

- [Roadmap](https://github.com/rine77/homeassistantedupage/discussions/172)
- [Diskussionen](https://github.com/rine77/homeassistantedupage/discussions)
- [Issues](https://github.com/rine77/homeassistantedupage/issues)
- [Pull Requests](https://github.com/rine77/homeassistantedupage/pulls)

## Unterstützung

Wenn dir diese Integration nützlich ist und du ihre Entwicklung unterstützen möchtest:

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-yellow?logo=buymeacoffee&logoColor=black)](https://www.buymeacoffee.com/rine77)

## Danksagung

Vielen Dank an alle, die mit Code, Tests, Übersetzungen, Berichten und Rückmeldungen beigetragen haben, und an die Maintainer von [edupage-api](https://github.com/EdupageAPI/edupage-api).

## Lizenz

Weitere Informationen findest du in der [Lizenzdatei](LICENSE) des Repositorys.