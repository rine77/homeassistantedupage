# Feldtest #178/#194: Hausaufgaben und Prüfungen aus `get_homework()`

**Status:** experimenteller Testbranch, kein Release und kein Merge nach `main`.
**Branch:** `experiment/194-homework-field-test` auf Basis `43e9827`.

## Was der Testbranch macht

Mit der Option **„Experimentell: Hausaufgaben- und Prüfungsquelle (Feldtest)“** lädt die Integration Hausaufgaben und Prüfungen aus `edupage-api` `get_homework()` statt aus der gemeinsamen Timeline.

- Die Zuordnung erfolgt nur über den verifizierten Kindkontext des jeweiligen Config Entry und den bestehenden Session-Lock; es werden keine Klassen- oder Gruppennamen ausgewertet.
- Angezeigt werden unterstützte Typen aus `HomeworkType.category`: Hausaufgaben, Prüfungen, Projekte und Tests. Unbekannte Schultypen werden nicht geraten.
- **Erledigungsstatus ist unbekannt.** `EduHomework` liefert keinen Status. Offene/überfällige Hausaufgaben und die nächste Frist bleiben deshalb `unknown`; Aufgaben ohne Fälligkeit (`due_next_lesson`) erhalten keinen erfundenen Termin.
- Die Timeline wird bei aktivierter Option nicht als stiller Ersatz verwendet. Schlägt `get_homework()` fehl, werden Kalender/To-do als nicht verfügbar markiert bzw. die Quellfreshness als fehlgeschlagen gespeichert.
- **Keine Hausaufgaben-/Prüfungs-Automationstrigger** aus dem Feldtest; auch Timeline-Triggers für Hausaufgaben und Prüfungen werden bei aktiver Option unterdrückt. Andere Ereignistypen bleiben unverändert.
- Keine Änderung an Notenlogik oder EduPage-Schreiboperationen.

Mit ausgeschalteter Option verhält sich die Integration wie bisher.

## Installation (manuell)

1. Laufende Integration sichern: Ordner `custom_components/homeassistantedupage` der aktuellen Installation kopieren (z. B. nach `edupage-backup/`).
2. Branch-ZIP herunterladen: `https://github.com/rine77/homeassistantedupage/archive/refs/heads/experiment/194-homework-field-test.zip`.
3. Home Assistant kurz stoppen, den Ordner `custom_components/homeassistantedupage` durch den Ordner `custom_components/homeassistantedupage` aus dem entpackten Branch ersetzen.
4. Home Assistant starten.
5. **Einstellungen → Geräte & Dienste → EduPage → Konfigurieren → Allgemeine Einstellungen** öffnen und **„Experimentell: Hausaufgaben- und Prüfungsquelle (Feldtest)“** aktivieren, dann speichern. Der Eintrag lädt neu.

## Kurzer Test für den Alltag

Für jeden konfigurierten Eintrag (Kind A und Kind B) kurz prüfen:

1. Kalender **„Assignments and exams“**: erscheinen die erwarteten Prüfungen und Hausaufgaben des jeweiligen Kindes? Sind Einträge beim falschen Kind?
2. To-do-Liste **„Homework“**: erscheinen die erwarteten Hausaufgaben des jeweiligen Kindes? Der Status wird absichtlich als unbekannt angezeigt.
3. Sensor **„Upcoming exams“**: zählt er die bevorstehenden Prüfungen?
4. Erwartetes Verhalten: **Open homework**, **Overdue homework** und **Next homework deadline** bleiben `unknown`; Hausaufgaben-/Prüfungs-Automationen lösen nicht aus.

Bitte nur knapp und ohne Namen, Aufgabentexte, Kennungen, Zugangsdaten oder Screenshots berichten, z. B.:

```text
Eintrag A: Kalender OK / gemischt / fehlt; Hausaufgaben OK / gemischt / fehlt; Prüfungssensor OK / falsch
Eintrag B: Kalender OK / gemischt / fehlt; Hausaufgaben OK / gemischt / fehlt; Prüfungssensor OK / falsch
Fehler/Warnungen im Log (ohne personenbezogene Inhalte):
```

## Rollback

1. Option **„Experimentell: Hausaufgaben- und Prüfungsquelle (Feldtest)“** unter Allgemeine Einstellungen deaktivieren und speichern (sofortiger Rückfall auf das bisherige Verhalten).
2. Oder komplette Rückkehr auf den gesicherten Ordner: Home Assistant stoppen, `custom_components/homeassistantedupage` mit dem Backup ersetzen, Home Assistant starten.

## Grenzen

- Kein Produktrelease; der Testbranch belegt keine allgemeine Kindbindung von `get_homework()` unter allen Bedingungen (externe Clients, gleichzeitige Zugriffe, Wahlfächer, Schuljahresgrenzen).
- Ein bekannter offener Fall bleibt: gruppenqualifizierte Einträge aus der Timeline werden nicht heuristisch zugeordnet; mit aktivierter Option kommen die Daten stattdessen aus `get_homework()`.
