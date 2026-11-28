# Schichtwechsel, Übernahme und Wiederherstellung

Kurzanleitung für eine zweite Person, die einen laufenden Sensorversuch übernimmt. Ziel: ohne mündliche Hilfe beantworten, **welche erwarteten Messstellen fehlen, welche letzte Messung brauchbar war, welche Zeitspanne unbekannt ist und wer den offenen Prüfschritt übernimmt.**

## 0. Zugang (vor dem Versuch ausfüllen)

| Angabe | Eintrag |
|---|---|
| Laptop / Standort | _offen – vom Team einzutragen_ |
| Benutzerkonto und wer das Passwort hat | _offen – nicht in dieses Repository schreiben_ |
| Repository-Pfad auf dem Laptop | _z. B. `C:\…\edth-hackathon-berlin`_ |
| Datenbank | `.local/workspace.sqlite3` (Standard) oder abweichender `--db`-Pfad: _offen_ |
| Empfangs-ESP32 / USB-Port | _offen_ |
| Erreichbare Ansprechperson Hardware | _offen_ |

Zugangsdaten gehören nicht in Git. Diese Tabelle enthält nur, **wo** sie liegen.

## 1. Anwendung starten oder prüfen, ob sie läuft

1. Terminal im Repository öffnen: `python src/server.py` (läuft der Dienst schon, bricht der zweite Start mit einem Adressfehler ab, unter Windows `WinError 10048`. Dann nur den Browser öffnen).
2. Chrome oder Edge: <http://localhost:8765>.
3. Kopfzeile lesen: `LIVE`/`TEST` mit Laufname heißt, dass ein laufender Versuch aktiv ist. `ARCHIV` heißt, dass ein importierter, schreibgeschützter Lauf geöffnet ist.
4. Erfassungsblock lesen: USB-Verbindung, aktive Sitzung, **letzter gespeicherter Eingang**, ausstehende/nicht gespeicherte Ereignisse. „USB nicht verbunden“ bedeutet, dass gerade nichts aufgezeichnet wird, egal wie frisch ältere Werte aussehen.

## 2. Die vier Übergabefragen

| Frage | Wo in der Anwendung |
|---|---|
| Welche erwarteten Messstellen fehlen? | Übersicht → Filter „Ergebnis: nicht erfüllt / unbekannt“. Zeile „X von N erwarteten Stationen erfüllt“. „nie gehört“ = in diesem Lauf nie empfangen. |
| Welche letzte Messung war brauchbar? | Station auswählen → Messkanäle: „letzter datierter Wert“ mit Quellzeit. Ein Wert ohne Quellzeit ist als „Zeit unbekannt“ markiert und zählt nicht als frisch. |
| Welche Zeitspanne ist unbekannt? | Hinweise → „Erfassungslücke“, Lauf → Sitzungen und Lücken. Im Übergabebericht unter „Erfassung“. In einer Lücke ist „nicht erfüllt“ nicht belegbar, dort steht „unbekannt“. |
| Wer übernimmt den offenen Prüfschritt? | Hinweise (Prüfschritt je Hinweis) und Aufgaben (Verantwortlich, nächster Schritt). Im Übergabebericht unter „Offene Aufgaben und Zuständigkeiten“. |

Der Tab **Übergabe** fasst alles als Bericht zusammen („Als Markdown speichern“, „Drucken“). Per API: `GET /api/runs/<id>/handover?format=markdown`.

## 3. Übernehmen

1. Hinweise durchgehen. Wer einen Hinweis gesehen hat und sich kümmert, bestätigt ihn mit Namen und Notiz. **Bestätigen schließt den Hinweis nicht.** Er verschwindet erst, wenn neue Daten die Ursache beheben.
2. Für jeden offenen Prüfschritt eine Aufgabe anlegen oder übernehmen: Lauf und Station verknüpfen, Verantwortliche Person, nächster Schritt.
3. Wesentliche Entscheidungen (z. B. Grenzwert geändert, Station aus dem Sollbestand genommen) mit Grund speichern. Die frühere Fassung bleibt in der Historie.
4. Sollbestand ändern nur über Lauf → Konfiguration mit Grund. Bewertungen vor der Änderung behalten ihre damalige Kriterienfassung.

## 4. USB neu verbinden

1. Empfänger anschließen, Baudrate laut Firmware (CC1101-Empfänger: **115200**), Adaptername eintragen, „USB verbinden“.
2. Meldet die Anwendung „Adapter wird bereits erfasst“, läuft in einem anderen Fenster schon eine Aufnahme. Dort weiterarbeiten oder jenes Fenster trennen. Nach 15 s ohne Lebenszeichen gibt der Dienst den Adapter frei.
3. Die Zeit zwischen Trennen und Neuverbinden erscheint als Erfassungslücke. Das ist gewollt.

## 5. Sicherung und Wiederherstellung

**Sichern während des Laufs:** Export-Schaltfläche (benennt den Lauf) → `lauf-<id>-<name>.json`. Aufgaben und Teamnotizen nur mit Häkchen „einschließen“. Für ein reines Messprotokoll zum Teilen weglassen. Der Export ist ein konsistenter Lesestand (`snapshot.maxEventId`). Zusätzlich die Datenbankdatei kopieren, wenn der Dienst steht.

**Wiederherstellen auf einem zweiten Laptop (leere Installation):**

1. Repository auschecken, `python src/server.py --db .local/wiederhergestellt.sqlite3`.
2. „Log öffnen“ → Exportdatei wählen. Der Import prüft die gesamte Datei, bevor er etwas schreibt. Bei einem Fehler meldet er die Stelle und importiert **nichts**.
3. Der Lauf erscheint als `ARCHIV` (schreibgeschützt). Mit dem Betrachtungszeitpunkt lässt sich jeder Moment des Laufs ansehen, auch Phasen ohne Ereignisse. Derselbe Zeitpunkt ergibt dieselben Stations-, Kanal-, Positions- und Ergebniszustände wie im Original (Test `test_export_restore_gives_the_same_state_at_second_40`).
4. Ein Archiv nimmt keine neuen Ereignisse an. Für die Fortsetzung einen neuen Lauf anlegen und den Sollbestand übernehmen.

**Datenbank nach Absturz:** Der Dienst schließt beim Start offen gebliebene Sitzungen mit ihrem letzten Lebensnachweis („Dienst neu gestartet: Ende unklar“). Bei einer Schema-Migration liegt die Sicherung `*.backup-schema1-*.sqlite3` neben der Datenbank.

## 6. Protokoll der Übernahme (für die Nutzungsabnahme)

| Feld | Eintrag |
|---|---|
| Datum, Uhrzeit Beginn/Ende | |
| Übernehmende Person (Rolle, nicht Entwickler des Systems) | |
| Benutzte Anleitung (diese Datei, Stand/Commit) | |
| Antworten auf die vier Fragen (vor Einsicht ins Rohprotokoll notiert) | |
| Abgleich mit Rohprotokoll: richtig / falsch / unvollständig | |
| Hilfeversuche (Anzahl, Inhalt) | |
| Zeit bis zur vollständigen Antwort | |
| Beobachtete Fehlinterpretationen | |

**Stand:** Diese Nutzungsabnahme wurde noch nicht durchgeführt (keine Testperson). Die Software und ihr Nachweisstand sind in [nachweisstand.md](nachweisstand.md) dokumentiert.
