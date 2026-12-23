# Feldtest #178/#194: Hausaufgaben und Prüfungen aus `get_homework()`

**Status:** experimenteller Testbranch, kein Release und kein Merge nach `main`.
**Branch:** `experiment/194-homework-field-test` auf Basis `43e9827`.

> Bitte möglichst in einer **isolierten Home-Assistant-Testinstanz** verwenden, nicht in der produktiven Familieninstanz.

## Was der Testbranch macht

Mit der Option **„Experimentell: Hausaufgaben- und Prüfungsquelle (Feldtest)“** lädt die Integration Hausaufgaben und Prüfungen aus `edupage-api` `get_homework()` statt aus der gemeinsamen Timeline.

- Die Zuordnung erfolgt über den verifizierten Kindkontext des jeweiligen Config Entry und den bestehenden Session-Lock; es werden keine Klassen- oder Gruppennamen ausgewertet.
- Angezeigt werden unterstützte Typen aus `HomeworkType.category`: Hausaufgaben, Prüfungen, Projekte und Tests. Unbekannte Schultypen werden nicht geraten.
- **Neue, getrennte Kalender-Entity:** Der bestehende Kalender „Assignments and exams“ bleibt unverändert und wird bei aktiver Option **nicht verfügbar** geschaltet. Die experimentellen Einträge erscheinen ausschließlich im zusätzlich angelegten Kalender **„Experimental assignments (field test)“**.
- Die bestehende Hausaufgaben-To-do-Liste zeigt bei aktiver Option die experimentellen Einträge. Ihr Zustand ist absichtlich `unknown`; Einträge haben einen unbekannten Erledigungsstatus und werden nicht als offen oder erledigt ausgegeben. Aufgaben-Details werden in der Beschreibung angezeigt.
- **Erledigungsstatus ist unbekannt.** `EduHomework` liefert keinen Status. „Open homework“, „Overdue homework“ und „Next homework deadline“ bleiben `unknown`; „Upcoming exams“ zählt die datierten Prüfungen/Projekte/Tests.
- Aufgaben ohne Fälligkeit (`due_next_lesson`) erhalten keinen erfundenen Termin und erscheinen nicht im Kalender.
- Die Timeline wird bei aktivierter Option nicht als stiller Ersatz verwendet. Schlägt `get_homework()` fehl oder schlägt der gesamte Coordinator-Refresh fehl, werden die experimentellen Anzeigen nicht verfügbar; sie gelten nie still als frisch.
- **Automatisierungstrigger:** Integrationsseitige Hausaufgaben-/Prüfungs-Events werden unterdrückt. Der bestehende Kalender wird deaktiviert, damit bestehende Kalender-Automationen keine experimentellen Einträge erhalten. Der neue Kalender ist klar als experimentell gekennzeichnet. Bereits vor der Aktivierung eingeplante Kalenderereignisse der alten Entity können ggf. noch einmal mit ihrem alten Timeline-Eintrag auslösen. Vom Nutzer bewusst konfigurierte allgemeine Home-Assistant-Automationen (z. B. State-Trigger auf der To-do-Liste oder Kalender-Trigger auf der neuen experimentellen Kalender-Entity) können weiterhin reagieren; deshalb bitte nur in einer Testinstanz verwenden.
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

1. **Neuer Kalender „Experimental assignments (field test)“**: erscheinen die erwarteten Prüfungen und Hausaufgaben des jeweiligen Kindes? Sind Einträge beim falschen Kind?
2. Der alte Kalender **„Assignments and exams“** ist bei aktiver Option nicht verfügbar (erwartet).
3. To-do-Liste **„Homework“**: erscheinen die erwarteten Hausaufgaben des jeweiligen Kindes? Der Listen-Zustand ist `unknown`, Einträge zeigen „Status: unknown“.
4. Sensor **„Upcoming exams“**: zählt er die bevorstehenden Prüfungen/Projekte/Tests?
5. Erwartetes Verhalten: **Open homework**, **Overdue homework** und **Next homework deadline** bleiben `unknown`; Integrations-Hausaufgaben-/Prüfungs-Automationen lösen nicht aus.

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
- Ein Kindkontext-Readback belegt nicht, dass eine spätere `get_homework()`-Antwort serverseitig an dasselbe Kind gebunden bleibt. Die positive A→B→A-Beobachtung aus #194 ist begrenzte Evidenz für einen kontrollierten Feldtest, keine allgemeine Sicherheit.
- Der bekannte Fall gruppenqualifizierter Timeline-Einträge wird nicht heuristisch gelöst; mit aktivierter Option kommen die Daten stattdessen aus `get_homework()`.
