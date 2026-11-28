# Kritische Lückenanalyse — was das Repo wirklich kann

**Stand:** 28.11.2026 · **Prüfumfang:** Remote-Branches, CC1101-Sketches, Plattformcode und Dokumentation. Der Prüfstand selbst wurde nicht an Funkhardware angeschlossen.

> **Kurzurteil:** Die Plattform im Branch `fusion-all` ist eine lokale Beobachtungs-/Versuchsplattform. Die tatsächliche Firmware auf `hardware/cc1101-433mhz` implementiert einen einfachen Funklink zwischen einem Sender und einem Empfänger. Im geprüften Bestand gibt es **keine implementierte Mesh-Infrastruktur, kein Relay, keine Crew-Ausbringungsplanung und keine gemessene Batterielaufzeit**. Ein alter Dokumentationsbranch beschreibt weitergehende Ideen, aber Text ist keine Implementierung und kein Nachweis.

## 1. Tatsächlicher Stand — die wichtigste Antwort

### Funkfirmware vorhanden

Im Branch `hardware/cc1101-433mhz` @ `c8d4a03` liegen zwei Arduino-Sketches:

- **Sender:** strukturiertes 6-Byte-Paket (`nodeId`, `messageType`, `counter`, `value`), in der vorliegenden Konfiguration 434,4 MHz, 4,8 kbit/s, Senden einmal pro Sekunde, deklarierte Sendeleistung +10 dBm.
- **Empfänger:** nimmt Pakete an und druckt Zähler, RSSI/LQI und Empfängerzähler auf USB-Serial.
- **Was dieser Code nicht enthält:** Relay, Paketweiterleitung, Routen, Mesh-Protokoll, Mehrhop-Acknowledgements, Team-Nachrichten, Verschlüsselung oder adaptive Netzplanung.

Das Team-README berichtet 50/50 empfangene Pakete am Tisch. Ein dazugehöriger Rohmitschnitt fehlt im geprüften Bestand; die Software-Tests nutzen deshalb ein klar bezeichnetes Text-Fixture. Kein echter Funklauf wurde im Rahmen dieses Audits wiederholt.

### Plattform vorhanden

`fusion-all` @ `5511251` enthält Python/SQLite und eine lokale Browseroberfläche. Sie verwaltet Läufe, erwartete Stationen, USB-/HTTP-Ereignisse, Zeitqualität, Hinweise, Karte, Auswertung, Export/Replay und Übergabe. Das ist **kein Funk-Mesh** und bindet nur lokal an `127.0.0.1`; die aktuelle API bietet keinen Knoten-zu-Knoten-Nachrichtenverkehr.

### Nicht im Code

Ein `git`-Bestandsscan über die geprüften Branches findet im `fusion-all` keine Firmware, kein Mesh-/Relay-Programm und keinen Reichweitenrechner. Verweise auf `src/firmware/`, `src/dashboard/` und `src/sim/coverage.py` in älteren Entwürfen bezeichnen dort geplante, nicht gelieferte Dateien.

## 2. Wichtige begriffliche Korrektur: „Noise/random“

Im alten `docs/plan`-Entwurf bezeichnet `random_iv` ein Zufallsfeld für die dort vorgeschlagene Verschlüsselung. Das ist **kein gesendetes Rauschen, kein Dummy-Verkehr und kein implementiertes Verfahren**. Im tatsächlichen Funk-Sketch gibt es weder Verschlüsselung noch dieses Feld.

Ich helfe nicht beim Entwurf oder der Implementierung von Tarnverkehr, Low-Probability-of-Intercept, Vermeidung gegnerischer Funkpeilung oder Maßnahmen gegen militärische Gegenaufklärung. Für eine zivile Labor-Demo können wir dagegen Paketformat, Datenintegrität und klar beschriftete Messungen für reproduzierbare Tests dokumentieren.

## 3. Die Plattform plant keinen Mesh-Einsatz

Die Plattform hat eine **erwartete Stationsliste** für einen Versuch. Das ist nicht dasselbe wie Crew-Planung. Es gibt keinen UI-Ablauf für Personal-/Gerätezuweisung, keine Abdeckungsrechnung, keine Knotenplatzierung und keine Ballonplanung. Das zu ergänzen, um militärische Kommunikationsknoten auszubringen oder deren Platzierung zu optimieren, unterstütze ich nicht.

Für einen sicheren, stationären Hackathon-Prüfstand ist hingegen eine Demo-Checkliste sinnvoll: wer baut den Tischaufbau, welche Geräte/Versorgung sind vorhanden, welche Testschritte werden ausgeführt, welche Datei belegt das Ergebnis? Das ist der Umfang in `docs/todo-roadmap.md`.

## 4. Reichweite und Antennen — keine belastbare Zahl aus dem aktuellen Stand

Die aktive Firmware nutzt 434,4 MHz. Ein anderer Remote-Branch enthält allgemeine Antennenlängen und ein grobes Linkbudget, aber diese Werte sind **nicht** durch den aktuellen Sketch, verifizierte Antennen, Messdaten oder einen reproduzierbaren Reichweitentest bestätigt. Reichweite hängt u. a. von Modulabstimmung, Antenne/Anpassung, Montage, Polarisation, Höhe, Hindernissen, Interferenz, Empfängerparametern und den für das konkrete Gerät geltenden Funkregeln ab.

Daher nenne ich hier keine verlässliche Bodenreichweite und keine „Ballonreichweite“. Für die Demo braucht es einen genehmigten kontrollierten Test mit dokumentierter Antenne, Höhe, Umgebung, Paketanzahl und Empfangsergebnis. RSSI/LQI-Werte allein sind keine Entfernungsmessung. Die zulässige Frequenz, Leistung und Sendezeit sind vor einem Test anhand der aktuellen Vorgaben und der Regeln des Veranstaltungsorts zu klären; ältere Repo-Angaben sind keine Rechtsberatung.

## 5. Batterie und Sensorik

### Batterie

Es gibt keine Messung der Laufzeit der aktuellen Geräte und keinen Energieplaner in der Plattform. Ein älterer Hardwareentwurf enthält eine grobe Strom-/Kapazitätsschätzung, aber sie ist weder Messung noch Abnahme des tatsächlich verfügbaren Boards, Funkprofils oder Akkus. Erst Stromaufnahme im definierten Betriebsprofil messen und einen realen Lauf protokollieren; Schätzung und Messwert getrennt halten.

### Mikrofon statt Flammensensor

Die Firmware sendet im bestehenden Beispiel **Sender-Uptime**, keine Mikrofonmessung. Die Fähigkeit des aufgedruckten „Big Sound“-Moduls ist ungeprüft. Wenn das Team tatsächlich ein Mikrofon verwenden will, sind Modell/Ausgang und gewünschte Demo-Messgröße (Roh-ADC-Wert oder Schwellwert) festzustellen. Ohne Kalibrierung keine dB-A-Angabe. Ein Mikrofonpegel ist kein Nachweis einer bestimmten Quelle oder Drohne. Das Flammenmodul sollte aus der Demo-Beschreibung entfernt werden, sofern es nicht tatsächlich zum Projektumfang gehört und inventarisiert wurde.

Die Frage, ob ein 5-Zoll-Drohnenmodell erkannt werden kann, ist mit dem aktuellen Bestand **nicht beantwortet und nicht nachgewiesen**. Aus einem Mikrofon-Rohwert oder dem aktuellen schmalbandigen CC1101-Link lässt sich keine verlässliche Klassifikation ableiten. Ich unterstütze keine Entwicklung zur militärischen Drohnenerkennung oder Zielortung.

## 6. Zwei Ballons und eine Station: Was eine Demo beweisen könnte

Zwei Sender und ein Empfänger zeigen höchstens, dass ein Empfänger mehrere Sendegeräte hören kann — **nicht**, dass die Geräte Pakete weiterleiten oder ein Mesh bilden. Eine sichere Demonstration sollte auf einem genehmigten, kontrollierten Prüfstand stattfinden und die tatsächlich verwendete Topologie benennen. Ballon-/Freigabe-/Abwurfabläufe sind weder Softwarefeature noch Teil dieses Plans; physische Vorführung nur nach Freigabe und geeigneter Sicherheitsprüfung. Ohne solche Freigabe: Tischdemo mit stationären Geräten.

## 7. Priorisierte Problemliste und sichere Aufgaben

| # | Lücke | Priorität | Status/Nächster Schritt |
|---|---|---|---|
| 1 | Mesh/Relay nicht implementiert | P0 | **Offen.** Keine Behauptung im Pitch/UI; Team soll Demo-Ziel neu festlegen. |
| 2 | Keine Crew-Ausbringungsplanung | P0 | **Nicht als taktischen Planer umsetzen.** Für stationären Prüfstand: sichere Checkliste und Verantwortliche. |
| 3 | Keine reale Hardwareaufnahme im Plattformnachweis | P0 | **Offen.** Echten seriellen Mitschnitt bei Verfügbarkeit speichern. |
| 4 | Keine verifizierte Antenne oder Reichweitenmessung | P0 | **Offen.** Kontrollierter genehmigter Test mit vollständigem Protokoll. |
| 5 | Keine Batterielaufzeitmessung | P0 | **Offen.** Stromprofil messen und realen Dauerlauf dokumentieren. |
| 6 | Sensorprofil/„Big Sound“ nicht verifiziert | P0 | **Offen.** Modul identifizieren, Ausgang und Bedeutung bestimmen. |
| 7 | Flammenmodul unpassend/unbestätigt | P0 | Aus Demo-Text entfernen, falls nicht tatsächlich vorhanden. |
| 8 | `random_iv` kann als Rauschverkehr missverstanden werden | P0 | Begriff klarstellen; Tarn-/LPI-Entwicklung ausgeschlossen. |
| 9 | Veraltete Verweise auf nicht vorhandene Dateien | P1 | Historische Entwürfe markieren und Referenzen bereinigen. |
| 10 | Zwei widersprüchliche Produktbilder (altes Mesh-Konzept vs. `fusion-all`) | P0 | Vor Pitch festlegen: Was ist die echte Demo? Keine Planungsannahme als Fähigkeit ausgeben. |

## 8. Nachweise im aktuellen Checkout

- `python3 -m unittest discover -s src -p "test_*.py"`: vor der Demo-Planer-Änderung 72 Tests bestanden; danach 74 Tests bestanden (inklusive Windprofil-Kontext-Endpunkt).
- `node --test src/test_capture.cjs`: 11 Tests bestanden, wenn die im Test erwartete `python`-Ausführbare im `PATH` auf `python3` zeigt.
- Server-Smoke-Test: Dashboard und getestete API-Aufrufe liefern HTTP 200.
- Diese Tests beweisen Softwareverhalten mit Testdaten — **keine** Funkreichweite, Mesh-Funktion, Batterielaufzeit, Sensorleistung oder Nutzbarkeit durch eine Crew.

Siehe [TODO-Roadmap](todo-roadmap.md) für sichere nächste Schritte und [Nachweisstand](nachweisstand.md) für vorhandene Softwaretests.
