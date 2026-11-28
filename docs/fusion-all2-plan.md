# `fusion-all2` — Arbeitsplan für die stationäre USB-Sensordemo

**Ziel:** Nachweisen, dass ein reales Sensorereignis am Labortisch zuverlässig im lokalen Dashboard und im Export ankommt, und separat messen, wie sich die Laptop-Software unter Last verhält. Das Dashboard steht bereits. Jetzt geht es um belastbare Zahlen, sichtbare Ausfälle und eine Demo, die ein zweites Teammitglied allein wiederholen kann.

**Grenze:** Stationärer Prüfstand und synthetische Eingaben für den Laptopdienst. Keine Änderungen an Funkfirmware, Sendeleistung, Antennenleistung oder Ausbringung. Keine Drohnensteuerung, Mesh-Einsatzplanung, Störfestigkeitsversuche über Funk oder Reichweiten-/Skalierungsbehauptungen über ein Funknetz. Berichte über Starlink und einzelne Kriegseinsätze sind keine Nachweise für diesen Aufbau. Das ist ein Plan, noch keine Implementierung.

## 1 · Was schon da ist — und was die Zahlen bedeuten

| Nachweis | Befund | Daraus folgt **nicht** |
|---|---|---|
| GitHub `main` (`9b9979b`, [PR #5](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/5)) | Feste Drei-Geräte-Kette mit abschnittsweiser Bestätigung und optionaler eigener Basis-Webseite. | Allgemeines Mesh-Routing; eine Bestätigung am ersten Gerät belegt keinen Eingang an der Basis. |
| `fusion-all` (`03dbbe2`), Basis für diesen Branch | Offline-Laptopdashboard mit USB-Parser für beide dokumentierten Formate, SQLite, Stationsstatus, Protokoll, Export/Replay. `REQUEST …` belegt am Tisch den unmittelbaren Eingang an der Basis; `value` ist Uptime, nicht Schallpegel oder UTC. | Dass der konkrete Aufbau hier angeschlossen, Ende-zu-Ende vermessen oder eine fehlende Messung nachgewiesen wurde. |
| [Vorhandener Lastbericht](nachweise/lasttest-1000-stationen.md) | Windows, 1.000 synthetische Stationskennungen, Ziel 150 Events/s, 60 s, 8 Worker: 9.000/9.000 gespeichert, ca. 117/s erreicht, HTTP-p95 201 ms. | 117/s als allgemeine Grenze für SQLite, die Laptopplattform oder den Funk. |
| Lokaler Kurztest auf demselben Code | Linux, 1.000 synthetische Stationskennungen, Ziel 150 Events/s, 8 s, 4 Worker: 1.200/1.200 gespeichert, ca. 150/s erreicht, HTTP-p95 8,7 ms, max. 25,3 ms. 72 Python- und 13 Node-Tests bestanden; für Node war ein temporärer `python`-Alias auf `python3` nötig. | Direkter A/B-Vergleich mit Windows, Langzeitstabilität oder Latenz ab Sensor. Beide bisherigen HTTP-p95-Werte schließen Warteschlange vor dem eigentlichen Request aus. |

## 2 · P0: Latenz messbar und berechenbarer machen

**Erste Aufgabe ohne Hardware:** `src/loadtest.py` um eine Zeitachse pro synthetischem Ereignis ergänzen. Der Lastplan legt unabhängig von freien Workern fest, wann jede ID fällig ist. Jede ID hat einen Ergebniszustand; eine verpasste oder erfolglose ID verschwindet nicht aus der Statistik.

| Größe | Definition | Was sie beantwortet |
|---|---|---|
| Startverzug | Beginn des HTTP-Aufrufs minus Sollzeit, auf derselben monotonen Uhr. | Staut sich der Lastgenerator schon vor dem Server? |
| HTTP-Bestätigung | Vollständig gelesene Antwort minus Beginn des HTTP-Aufrufs. | Wie lange dauerte der lokale Aufruf inklusive erfolgreicher Speicherung? Bei Nicht-2xx gesondert ausweisen. |
| Sollzeit bis Bestätigung | Vollständig gelesene Bestätigung minus Sollzeit. | Wie spät war ein zugesagter Messwert einschließlich des Startverzugs? |
| Fristquote | Anzahl erfolgreich bestätigter IDs innerhalb der Frist geteilt durch **alle angebotenen IDs**. | Wie oft kam die Software rechtzeitig an, ohne Fehler oder nicht gestartete IDs wegzumitteln? |
| Datenalter im Dashboard | Betrachtungszeit minus jüngste **brauchbare Quellzeit** eines Kanals. | Wie frisch ist der angezeigte Zustand? Ohne brauchbare Quellzeit: `unbekannt`, nicht `0 ms`. |

Mit `time.perf_counter_ns()` messen, nicht mit der Kalenderuhr. Latenzquantile für erfolgreiche Bestätigungen **mit Nenner** berichten: p50/p95/p99/max, dazu Fristquote, fehlende IDs und Fehler. `storedAt` wird in `Store.append()` **vor** der Schreibtransaktion gesetzt und ist kein Commit-Zeitpunkt. Der HTTP-Test misst weder die Browseranzeige noch USB oder den Sensor. Wenn wir später die Anzeige separat messen, dann vom Eingang einer vollständigen USB-Zeile im Browser bis zum beobachtbaren UI-Update, mit eigener Beschriftung und derselben Browser-Uhr.

### Vergleichsläufe und Abnahme

Vor der Änderung einmal die vorhandene Baseline laufen lassen. Der aktuelle Befehl schreibt nur den bisherigen Bericht, noch keine Sollzeitlatenz:

```bash
python3 src/loadtest.py --stations 1000 --rate 150 --duration 60 --workers 4
```

1. Auf **demselben** Laptop und Code-Stand laufen lassen: 100 und 1.000 künstliche Kennungen; zuerst 50, dann 150 angebotene Events/s, je 60 s ab festgelegtem Messbeginn, je drei Wiederholungen; Workerzahl pro Vergleich konstant. Frontend-Last vorher festlegen und dokumentieren, nicht nebenbei ändern.
2. Gleiche IDs und dieselbe Gesamtmenge einmal gleichmäßig und einmal mit kurzen Bursts anbieten. Nach fester Nachlaufzeit gespeicherte IDs gegen den Sollbestand abgleichen. Offene, fehlende und verspätete IDs sowie Zeit/Rückstand bis zum Ende ausweisen. Für die Datenrate auch Ereignisgröße, angebotene Byte/s und gespeicherte Byte/s am Laptop festhalten. Keine Aussage über Funkbandbreite oder reale Stationen.
3. **Vorschlag für eine erste Demo-Schwelle**, kein gemessener Wert: bei 50 angebotenen Events/s mindestens 99 % innerhalb von 250 ms ab Sollzeit und nach dem Nachlauf keine fehlenden IDs im normalen Lauf. 150/s ist zunächst ein Messpunkt, keine Zusage. Wenn die Baseline scheitert, den Befund festhalten, nicht nachträglich Kennzahlen wechseln.
4. Einen lokalen Fehlertest ergänzen: künstlichen Timeout nach erfolgreicher Speicherung und temporären Schreibfehler nachstellen. Dieselbe `captureId` wiederverwenden; am Ende keine doppelte Speicherung, offene Zustellung sichtbar. Keine Fehler in einer laufenden Teamerfassung injizieren.

**Dateien:** `src/loadtest.py`, neue isolierte Messlogik-Tests im `src/`-Testbestand und ein Bericht unter `docs/nachweise/`. Bericht je Profil: Commit, Rechner/OS/Python, Worker, DB neu/vorbefüllt, Profil und Wiederholung, angeboten/gestartet/bestätigt/gespeichert/fehlend, Fristquote, Quantile, maximale Rückstandsdauer. Test mit absichtlich blockiertem Worker: Startverzug wächst, auch wenn die HTTP-Antwort schnell bleibt.

## 3 · P0/P1: Fairness statt pauschaler Priorität

Eine Priorität pro Gerät ist keine dumme Idee, aber hier die falsche Standardannahme: Eine besonders laute Quelle soll nicht alle anderen aus der Ansicht verdrängen. Es geht um **lokale Verarbeitung nach dem USB-Eingang**, nicht darum, wer über Funk zuerst sendet.

| Kandidat | Wo im Laptop sinnvoll | Entscheidung |
|---|---|---|
| FIFO + Rückstand anzeigen | Einfache Baseline für die Erfassung. | Zuerst messen. In `app.js` wartet die Leseschleife pro Zeile auf `capture()`, einschließlich Wiederholungen. Browser- und HTTP-Rückstand bei einer Störung getrennt prüfen. |
| Latest-value / coalescing | In der **Ansicht** pro Messkanal nur den aktuellen Zustand rendern, nicht jede Zwischenaktualisierung. | Erster Kandidat, falls die UI der Engpass ist. Rohjournal und Export bleiben vollständig; ältere/undatierte Werte dürfen einen jüngeren datierten Zustand nicht überschreiben. |
| Round Robin pro Quelle; bei ungleichen Größen Deficit Round Robin als Vergleich | Rein synthetischer Test der lokalen Hintergrund- oder Ansichtswarteschlange: fluten wenige Quellen die Anzeige? | Nur untersuchen, wenn die Baseline eine Schieflage zeigt. Normale und laute Quellen mit derselben Lastspur vergleichen; Fristquote pro Quelle auswerten. Kein Algorithmus wird allein wegen seines Namens gebaut. |
| Kleine Sammeltransaktionen | Nur für die lokale DB, wenn Messung tatsächlich Schreibwartezeit als Engpass zeigt. SQLite serialisiert Schreibtransaktionen. | Nicht zusammen mit UI-Änderungen testen. ACK erst nach Commit; Fehler des ganzen Batches, Wiederholung und stabile IDs ausdrücklich prüfen. Keine unbeschränkte Queue. |

Bei Überlast keine stillen Verluste im Journal. UI-Zusammenfassung und Journal getrennt halten. Fehlerpfad in `capture.js` und `app.js` beobachten, bevor wir die Leseschleife umbauen. **Abnahme:** Dieselbe Lastspur mit und ohne Änderung; eine Änderung bleibt nur, wenn sie den benannten Engpass verbessert, die Fehlermeldungen nicht verschlechtert und alle bisherigen Parser-, Export- und Replay-Tests bestehen.

## 4 · P0/P1: Tischhardware, Energie und Akkuwechsel

**Für die erste Demo nichts am Funk umbauen.** Vorhandene passende Antenne am Modul belassen und nur dokumentieren, welche Module/Antenne/Stromquelle tatsächlich montiert waren. Antennen enthalten keinen Energievorrat und verändern die Datenrate nicht durch Akkuentladung. Zwei Wochen zu 15 Minuten bei gleicher nutzbarer Energie entsprächen rechnerisch der **1.344-fachen mittleren elektrischen Leistungsaufnahme**; das ist keine verfügbare Betriebsart und keine Bandbreitenprognose. Keine absichtliche Schnell- oder Tiefentladung.

| Aufgabe | Vorgehen am Labortisch | Abnahme |
|---|---|---|
| **P0** Echter Mitschnitt | Basis per USB betreiben und einen definierten Sensorreiz auslösen. Prüfen, ob die Basis eine `REQUEST`-Zeile liefert, das Dashboard sie richtig interpretiert und der Export sie enthält. Einen Screenshot oder anonymisierten Export als Beleg ablegen. | Ein beobachteter Eingang im Rohjournal und derselbe Datensatz im Export. Reiz ohne Empfang bleibt ein separater Befund; Demo-Fixture niemals als Live-Daten ausgeben. |
| **P0** Unterbrechung sichtbar | USB am **Bench-Aufbau** trennen, Unterbrechung beobachten, neu verbinden und den nächsten Eingang prüfen. Beim Aufwachen aus einem Neustart keine Kontinuität erfinden. | Lücke im Dashboard und Export sichtbar, alte Messwerte bleiben historisch, erneuter Eingang ist einem Lauf und einer Erfassungssitzung zuordenbar. |
| **P1** Energie messen | Ein handelsübliches USB-Leistungsmessgerät an einem isolierten, stationären Aufbau verwenden. Versorgung, Leerlauf, aktive Messung und Neustart erfassen; bei geplantem Sleep den gesamten Sensoraufbau messen, nicht nur den Controller. Die USB-Basis bleibt für die Demo wach. Keine Schlafannahme für den laufend abgefragten Schallsensor. | Wh pro Messintervall bzw. mittlere elektrische Leistung mit Messdauer dokumentieren. Eine Laufzeitschätzung als Schätzung markieren; Batterieschildwerte und nutzbare Energie am Ausgang nicht gleichsetzen. |
| **P1** Akkuwechsel vs. Hardwaretausch | Wenn Netzversorgung nicht genügt: für einen einzelnen stationären Sensor eine fertige USB-Powerbank im freigegebenen Betriebsbereich ausprobieren. Erst ein dokumentierter Kaltwechsel, kein eigener Hot-Swap-Aufbau. | Sekunden vom Ausschalten bis zur nächsten bestätigten Aufzeichnung messen; prüfen, ob die Powerbank bei kleiner Last selbst abschaltet. Gegen Kosten und Wiederanlaufzeit eines Ersatzgeräts abwägen. |

**Entscheidung vertagen:** Kein neues Board, Akku-Management, Antennenvergleich oder Dauerlaufversprechen ohne einen reproduzierbaren Messwert. [Basisstation und Energieoptionen](basisstation-fusion.md) enthält den vorhandenen Anschluss- und USB-Abgleich.

## 5 · P0/P1: Daten schützen und Ausfälle sichtbar machen

- **P0 — Datenminimierung:** Server auf Loopback lassen. Keine WLAN-Freigabe, keine Schlüssel, Zugangsdaten oder realen Positions-/Teamdaten in Git bzw. Demo-Dateien. Für die Demo nur den nötigen Export nutzen; Teamnotizen nicht standardmäßig mit ausgeben. Lokale Aufzeichnungen inkl. SQLite-Nebendateien und Exporten auf OS-verschlüsseltem Speicher belassen.
- **P1 — Exportübergabe:** Bei vertraulichen Dateien nur einen freigegebenen verschlüsselten Ablage-/Transferweg verwenden; keine eigene Kryptografie in App oder Firmware. Mit zwei Teammitgliedern einmal prüfen: berechtigter Empfänger kann die geschützte Datei öffnen und einen Export als Archiv importieren; es bleiben keine Klartextkopien in gemeinsam genutzten Ordnern. Loopback und Datenträgerverschlüsselung schützen nicht vor einer Person oder einem Prozess, die bzw. der bereits Zugriff auf das entsperrte Konto hat.
- **P0 — Ausfall statt „Anti-Jamming“:** Für diese Demo werden fehlende Eingaben, USB-Abbruch, lokaler HTTP-Timeout und eine nicht verfügbare Test-DB geprüft. Das sind Laptop-/Bench-Fehler, keine Störfestigkeitstests. Ergebnis `unbekannt` bei fehlender Erfassungsabdeckung nicht als „alles OK“ darstellen. [Nachweisstand](nachweisstand.md) und die vorhandenen Tests zeigen, welche Pfade bereits abgedeckt sind.

## 6 · Was das Team als Nächstes macht

| Reihenfolge | Rolle (Namen im Team festlegen) | Abgabe |
|---|---|---|
| **1 · Parallel startbar** | Software/Messung | PR für den lokalen Messharness: Startverzug + Sollzeitlatenz + Fristquote; dieselbe Baseline dreimal ausführbar. Keine Dashboard-Neuentwicklung. |
| **1 · Parallel startbar** | Hardware/Tischaufbau | Live-Lauf mit Empfang, gezogener USB-Leitung, Wiederanlauf und Export; jeweils Ist-Zustand und Ausrüstung notieren. Falls keine Hardware verfügbar ist: als offen markieren. |
| **2 · Nach Messung** | Software + eine zweite Person als Prüfer | Genau **einen** Engpass wählen, kontrolliertes A/B durchführen und den Lauf nach der [Übergabeanleitung](uebergabe-anleitung.md) nachvollziehen. |
| **3 · Optional** | Hardware + Demo-Verantwortliche | Strom-/Kaltwechselmessung und geschützte Exportübergabe demonstrieren, falls der gemessene Nutzen den Aufwand rechtfertigt. |

**Demo fertig**, wenn wir einen echten, nachvollziehbaren Eingang, eine sichtbar unterbrochene und wiederaufgenommene Aufnahme sowie einen separat beschrifteten synthetischen Lastlauf zeigen können. Ein zweites Teammitglied kann anhand der Dokumentation dieselben Schritte wiederholen. Ohne realen Eingang bleibt die Demo ausdrücklich eine Softwaredemo.

### Quellen für die Entscheidungen

- [wrk2: Sollzeit statt tatsächlichem Start messen](https://github.com/giltene/wrk2) und [Python `perf_counter_ns`](https://docs.python.org/3/library/time.html#time.perf_counter_ns) — Messmethodik für den lokalen Dienst.
- [Age of Information: An Introduction and Survey](https://doi.org/10.1109/JSAC.2021.3065072) — Datenfrische ist nicht dasselbe wie die Latenz eines einzelnen Requests.
- [RFC 8290](https://www.rfc-editor.org/rfc/rfc8290.html) — Hintergrund zu fairen Warteschlangen; Referenz, keine Empfehlung zur Übernahme des ganzen Protokolls.
- [SQLite: Isolation](https://sqlite.org/isolation.html) und [FAQ: Transaktionen](https://sqlite.org/faq.html#q19) — warum mehr parallele SQLite-Writer allein das Problem nicht lösen.
- [Espressif: Strommessung und zusätzliche Verbraucher auf Dev-Boards](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-guides/current-consumption-measurement-modules.html) — warum wir den vollständigen Aufbau und nicht nur den Chip messen.
- [NIST SP 800-111: Storage Encryption](https://csrc.nist.gov/pubs/sp/800/111/final) — Schutz lokal gespeicherter Dateien und Wechseldatenträger.
