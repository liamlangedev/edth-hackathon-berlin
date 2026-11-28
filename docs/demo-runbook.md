# Stationäre Demo — Runbook und Abnahme

**Ziel:** In höchstens fünf Minuten zeigen, was heute tatsächlich läuft: eine lokale Plattform und der dokumentierte CC1101-Sender/Empfänger-Punkt-zu-Punkt-Link. Dieses Runbook ist für einen stationären Prüfstand, keine Anleitung zum Ausbringen, Freigeben oder Abwerfen von Geräten.

## Vorbedingungen

- [ ] Veranstalter/Betreuung haben den Funkbetrieb am benannten Ort und mit den konkreten Geräten ausdrücklich freigegeben. Bei fehlender Freigabe keinen Funk senden.
- [ ] Inventar mit tatsächlicher Boardrevision, Funkmodul-Aufdruck/Band, Firmware-Commit, Antenne, Stromquelle und verantwortlicher Person ausgefüllt.
- [ ] Funkband, Antennen und Einstellungen am realen Aufbau abgeglichen; ältere Branch-Dokumente sind kein Beleg für den vorhandenen Aufbau oder aktuelle Zulässigkeit.
- [ ] Akkus/Versorgung auf Schäden geprüft; Laden und Betrieb nach den Vorgaben der konkreten Zelle und des Boards.
- [ ] Laptop startet sauber mit `python3 src/server.py`; Dashboard erreichbar unter `http://localhost:8765`.
- [ ] Exportordner bereit; Testlauf ist vom Live-Lauf klar getrennt.

## Operator-Pipeline in der Plattform

Die Hauptnavigation folgt vier Schritten: **Vorbereiten → Aufnehmen → Auswerten → Übergeben**. Karte, Hinweise, Protokoll, Laufkonfiguration und Aufgaben sind zusätzliche Detailansichten („Weitere Ansichten"), keine unabhängigen Pflichtphasen.

1. **Vorbereiten:** Im Tab „Demo-Plan" Inventar, Rollen, Freigabe, Wind-/Wetterkontext und Bedingungen erfassen. Wind aus `wind-forecast-sample.json` ist ein gespeichertes Vorhersagemodell, keine aktuelle Messung.
2. **Aufnehmen:** Im Stations-Dashboard den Lauf auswählen und — wenn freigegeben — USB-Erfassung starten. Im Sketch sendet jede Quelle ein 6-Byte-Paket pro Sekunde bei konfigurierten 4.800 bit/s; 6 B/s ist nur die rohe Nutzlast-Obergrenze dieses Testmusters, kein tatsächlich erreichbarer Durchsatz oder Mesh-Kapazität.
3. **Auswerten:** Die UI zeigt Ereignisse/Stationszustände. Im Demo-Plan eingetragene Zähler berechnen Empfangsquote und Nettopayload-Rate. Diese Werte hängen von einem echten Messprotokoll ab.
4. **Übergeben:** Exportiere den Demo-Plan separat als JSON und exportiere den Lauf aus der Plattform. Der Demo-Plan liegt aktuell nur im Browser (`localStorage`) und ist **nicht** Teil des Plattform-Laufexports.

Antennen beeinflussen Linkreserve und Empfangsbedingungen, nicht die konfigurierte Bitrate. Reichweite und gleichzeitige Quellen-Kapazität sind für die konkreten Geräte und Antennen noch zu messen. RSSI/LQI ist keine direkte Entfernungsmessung.

## Demo-Ablauf (stationär)

| Zeit | Schritt | Was sichtbar sein soll | Was es beweist / nicht beweist |
|---|---|---|---|
| 0:00–0:45 | Plattform öffnen; Laufname, Sollbestand und `NOT CONNECTED`-Zustand erklären | Keine synthetischen Messwerte als Live | Lokale Software startet; kein Funknachweis |
| 0:45–1:30 | Empfänger per USB verbinden; echten Sender verwenden, wenn freigegeben | Empfangszeilen, Rohprotokoll, RSSI/LQI und Empfangszeit | Nur Empfang an diesem Prüfstand; keine End-to-End-Zustellung, Reichweite oder Mesh |
| 1:30–2:15 | Zweiten unabhängigen Sender nur verwenden, falls Inventar und Freigabe dies erlauben | Zwei Stations-IDs als getrennte Quellen | Mehrere Sender werden empfangen; es beweist keine Weiterleitung |
| 2:15–3:00 | Eine Quelle kontrolliert pausieren | Letzter Empfang bleibt mit Zeit; Erfassungszustand getrennt | UI unterscheidet Empfangsstille vom Anschlusszustand; Stille beweist keinen Gerätedefekt |
| 3:00–4:00 | Rohereignis öffnen, Export erzeugen und als Archiv laden | Beleg ist vom Dashboard aus wiederauffindbar | Software-Export/Replay; kein Sensor- oder Funkleistungsnachweis |
| 4:00–5:00 | Demo-Plan als JSON exportieren; Grenzen explizit nennen | Plan-JSON und Plattformarchiv separat sichern; Mesh/Relay, Batterie, Antenne/Reichweite und Sensorstatus „offen“ | Ehrliche Abgrenzung statt unbelegtem Pitch |

## Abnahmebogen für echte Messungen

### Funklink (nur nach Freigabe)

| Feld | Eintrag |
|---|---|
| Datum, Ort, verantwortliche Person | |
| Veranstalter-/Standortfreigabe und Einschränkungen | |
| Sender-/Empfänger-Board und Firmware-Commit | |
| Funkmodul-Aufdruck und bestätigtes Band | |
| Antenne: Typ, Anschluss, Montage | |
| Tatsächlich konfigurierte Frequenz/Leistung/Modulation | |
| Abstand und Gerätehöhe | |
| Hindernisse/Umgebung/Wetter | |
| Gesendete eindeutige Pakete | |
| Empfangene gültige Pakete / Fehler | |
| RSSI/LQI-Rohdaten/Logpfad | |
| Abweichungen und Wiederholungen | |

Berichte nur die beobachteten Bedingungen und Zähler. Ein einzelner Linktest ist kein allgemeiner Reichweitenwert.

### Batterie / Sensor

| Feld | Eintrag |
|---|---|
| Board, Funkmodul, Sensoridentität | |
| Zellmodell, Nennkapazität, Ladezustand zu Beginn | |
| Betriebsprofil (RX/TX/Sleep/Sensorintervall) | |
| Messgerät und Messmethode für Strom | |
| Mittel-/Spitzenstrom und Versorgungsspannung | |
| Start-/Endzeit des realen Dauerlaufs | |
| Unterbrechungen, Reset oder Abschaltung | |
| Sensor-Rohwert/Status und Stimulus | |
| Kalibrierung/Einheit oder ausdrücklich „unkalibriert“ | |

**Keine Laufzeit aus Kapazität/Strom als gemessene Wahrheit ausgeben.** Eine Hochrechnung nennt Annahmen und bleibt klar als Schätzung beschriftet.

## Demo-Sprache: zulässige und unzulässige Kurzform

- **Zulässig:** „Wir haben am stationären Prüfstand X von Y dokumentierten Testpaketen empfangen.“
- **Nicht zulässig ohne eigenen Nachweis:** „Das Mesh routet“, „das Relais leitet weiter“, „Selbstheilung“, „so weit reicht es“, „der Akku hält N Stunden“, „die Station erkennt eine Drohne“.
- Zwei Ballons und eine Empfangsstation sind kein Mesh-Nachweis. Jede Funkquelle am Empfänger ist zunächst nur eine Quelle. Eine Relay-Behauptung braucht einen Test, in dem der Ziel-Empfänger die direkte Quelle nachweislich nicht hört und das Paket über einen belegten Zwischenknoten ankommt.
- Die aktuelle Plattform erreicht andere Funkteilnehmer nicht über das Netz: sie bindet an `127.0.0.1`. Sie ist heute ein lokales Beobachtungswerkzeug.

## Abbruchkriterien

Demo nicht starten oder sofort beenden bei fehlender Freigabe, unklarer Funkkonfiguration, beschädigter/aufgeblähter Batterie, überhitztem Bauteil, unerwarteter physischer Bewegung oder fehlender Aufsicht. Keine Ballon-, Freigabe- oder Abwurfdemonstration in diesem Runbook.
