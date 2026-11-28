# `fusion-all2` — Arbeitsplan für die stationäre USB-Sensordemo

**Ziel:** Nachweisen, dass ein reales Sensorereignis am Labortisch zuverlässig im lokalen Dashboard und im Export ankommt, und separat messen, wie sich die Laptop-Software unter Last verhält. Das Dashboard steht bereits. Jetzt geht es um belastbare Zahlen, sichtbare Ausfälle und eine Demo, die ein zweites Teammitglied allein wiederholen kann.

**Grenze:** Stationärer Prüfstand und synthetische Eingaben für den Laptopdienst. Keine Änderungen an Funkfirmware, Sendeleistung, Antennenleistung oder Ausbringung. Keine Drohnensteuerung, Mesh-Einsatzplanung, Störfestigkeitsversuche über Funk oder Reichweiten-/Skalierungsbehauptungen über ein Funknetz. Berichte über Starlink und einzelne Kriegseinsätze sind keine Nachweise für diesen Aufbau. Das ist ein Plan, noch keine Implementierung.

## 0 · Stand der Umsetzung (28.11.2026)

Umgesetzt ist der Softwareteil von Abschnitt 2 und der Vergleich aus Abschnitt 3. Alles davon ist **synthetisch am Laptopdienst auf Loopback** gemessen. Abschnitte 4 und 5 brauchen Tischhardware bzw. eine zweite Person und bleiben offen.

| Aufgabe | Stand | Wo / Nachweis |
|---|---|---|
| Zeitachse je ID unabhängig von freien Workern, Ergebniszustand je ID | umgesetzt | `src/measurement.py` (`schedule`, `outcome`, `summarize`) |
| Startverzug, HTTP-Bestätigung, Sollzeit bis Bestätigung getrennt messen | umgesetzt, `time.perf_counter_ns()` | `src/measurement.py`, `src/loadtest.py` |
| Fristquote mit Nenner = **alle angebotenen** IDs, Quantile p50/p95/p99/max | umgesetzt | `summarize()`, Berichtstabellen |
| Nachlauf, Sollbestand gegen gespeicherte IDs, offene/fehlende/verspätete IDs | umgesetzt | `src/loadtest.py` (`--drain`, `store_check`) |
| Wiederholungen, Matrix 100/1.000 Kennungen × 50/150/s | gelaufen, je drei Wiederholungen | [Bericht](nachweise/lasttest-fusion-all2-sollzeit.md) |
| gleichmäßig gegen kurze Schübe, gleiche IDs und Gesamtmenge | gelaufen (1.000/150/s, drei Wiederholungen) | dito |
| Ereignisgröße, angebotene und gespeicherte Byte/s | umgesetzt | dito |
| Datenalter im Dashboard: ohne brauchbare Quellzeit `unbekannt` statt 0 ms | geprüft | `test_undated_channel_shows_unknown_age_instead_of_zero` |
| Fehlerpfad: Timeout nach Speicherung, temporärer Schreibfehler, DB nicht verfügbar, gleiche `captureId` ohne Doppelspeicherung | umgesetzt, 21 Tests | `src/test_measurement.py` (`FaultTests`) |
| fairer Vergleich FIFO / Latest-Value / Round Robin / Deficit Round Robin | simuliert, Entscheidung dokumentiert | Simulationsblock im Bericht |
| Messergebnis im Dashboard sichtbar (Fristquote, Startverzug, ACK, Sollzeit, Datenalter, Simulationen) | umgesetzt | `POST/GET /api/measurements`, `src/static/measurement.js`, Tab „Messung“, `loadtest.py --publish` |
| echter USB-Eingang, gezogene Leitung, Wiederanlauf, Export | **offen** — keine Hardware angeschlossen | Abschnitt 4 |
| Strommessung, Kaltwechsel, geschützte Exportübergabe | **offen** — braucht Tischaufbau bzw. zweite Person | Abschnitte 4 und 5 |

**Befund (nur Software):** Bei 50 angebotenen Events/s lag jede angebotene ID in allen sechs Läufen (100 und 1.000 Kennungen, je drei Wiederholungen) innerhalb von 250 ms ab Sollzeit und war nach dem Nachlauf gespeichert. Bei 150/s kamen 99,98–100 % innerhalb der Frist an, ebenfalls ohne fehlende IDs. Kurze Schübe derselben Menge erhöhen den **Startverzug** (p95 rund 86–90 ms) und die Sollzeit (p95 rund 112–117 ms), nicht die Zahl der Verluste (99,66–99,82 % in der Frist). Der alte Wert `HTTP-p95 8,7 ms` war eine Antwortzeit ab tatsächlichem Beginn und enthielt den Warteschlangen-Anteil nicht.

**Entscheidung zur Warteschlange:** Die Messung zeigt keine Schieflage zwischen Stationen (Fristquote je Station mindestens 88,89 % bei 150/s, 100 % bei 50/s; die Abweichungen entstehen in den ersten Requests eines Laufs). Deshalb bleibt FIFO in `app.js` **unverändert**; Round Robin und DRR bleiben simuliert ([Bericht](nachweise/lasttest-fusion-all2-sollzeit.md#faire-warteschlange-simulation)). Latest-Value ist der erste Kandidat, falls die Anzeige zum Engpass wird: im Modell verdrängt keine ältere undatierte Aktualisierung einen jüngeren datierten Zustand, weil nur der jüngste Wert je Kanal gerendert wird, während Rohjournal und Export vollständig bleiben.

**Nicht getan:** Firmware, Antenne, Sendeleistung, Drohnensteuerung, Funk-Hochleistungsmodi, Anti-Jamming, neue Hardware. Ohne echten USB-Eingang bleibt die Demo eine Softwaredemo.


## 1 · Was schon da ist — und was die Zahlen bedeuten

| Nachweis | Befund | Daraus folgt **nicht** |
|---|---|---|
| GitHub `main` (`9b9979b`, [PR #5](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/5)) | Feste Drei-Geräte-Kette mit abschnittsweiser Bestätigung und optionaler eigener Basis-Webseite. | Allgemeines Mesh-Routing; eine Bestätigung am ersten Gerät belegt keinen Eingang an der Basis. |
| `fusion-all` (`03dbbe2`), Basis für diesen Branch | Offline-Laptopdashboard mit USB-Parser für beide dokumentierten Formate, SQLite, Stationsstatus, Protokoll, Export/Replay. `REQUEST …` belegt am Tisch den unmittelbaren Eingang an der Basis; `value` ist Uptime, nicht Schallpegel oder UTC. | Dass der konkrete Aufbau hier angeschlossen, Ende-zu-Ende vermessen oder eine fehlende Messung nachgewiesen wurde. |
| [Vorhandener Lastbericht](nachweise/lasttest-1000-stationen.md) | Windows, 1.000 synthetische Stationskennungen, Ziel 150 Events/s, 60 s, 8 Worker: 9.000/9.000 gespeichert, ca. 117/s erreicht, HTTP-p95 201 ms. | 117/s als allgemeine Grenze für SQLite, die Laptopplattform oder den Funk. |
| Lokaler Kurztest auf demselben Code | Linux, 1.000 synthetische Stationskennungen, Ziel 150 Events/s, 8 s, 4 Worker: 1.200/1.200 gespeichert, ca. 150/s erreicht, HTTP-p95 8,7 ms, max. 25,3 ms. 72 Python- und 13 Node-Tests bestanden; für Node war ein temporärer `python`-Alias auf `python3` nötig. | Direkter A/B-Vergleich mit Windows, Langzeitstabilität oder Latenz ab Sensor. Beide bisherigen HTTP-p95-Werte schließen Warteschlange vor dem eigentlichen Request aus. |
| [Neuer Sollzeit-Lasttest](nachweise/lasttest-fusion-all2-sollzeit.md) (`fusion-all2`, 28.11.2026) | Linux, 100 und 1.000 Kennungen, 50 und 150 angebotene Events/s, je drei Wiederholungen à 60 s: bei 50/s 100 % innerhalb von 250 ms ab Sollzeit, bei 150/s 99,98–100 %, jeweils 0 fehlende IDs, Startverzug p95 ≤ 0,3 ms. | Funkkapazität, Sensor- oder Browserlatenz. 150/s ist ein Messpunkt dieses Laptops, keine Zusage. |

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

**Dateien:** `src/loadtest.py`, neue isolierte Messlogik-Tests im `src/`-Testbestand und ein Bericht unter `docs/nachweise/`.

**Umgesetzt:** Messlogik in `src/measurement.py` (Zeitachse, Zustände, Quantile, Datenalter, Warteschlangenvergleich), Lasttest in `src/loadtest.py` (`--matrix`, `--repeat`, `--pattern burst`, `--deadline-ms`, `--drain`, `--retry`, `--prefill`), Tests in `src/test_measurement.py`, Bericht [nachweise/lasttest-fusion-all2-sollzeit.md](nachweise/lasttest-fusion-all2-sollzeit.md).

```bash
python3 src/loadtest.py --matrix --repeat 3 --duration 60 --workers 4 --burst-compare \
  --report docs/nachweise/lasttest-fusion-all2-sollzeit.md
python3 -m unittest discover -s src -p "test_*.py"
``` Bericht je Profil: Commit, Rechner/OS/Python, Worker, DB neu/vorbefüllt, Profil und Wiederholung, angeboten/gestartet/bestätigt/gespeichert/fehlend, Fristquote, Quantile, maximale Rückstandsdauer. Test mit absichtlich blockiertem Worker: Startverzug wächst, auch wenn die HTTP-Antwort schnell bleibt.

## 3 · P0/P1: Fairness statt pauschaler Priorität

Eine Priorität pro Gerät ist keine dumme Idee, aber hier die falsche Standardannahme: Eine besonders laute Quelle soll nicht alle anderen aus der Ansicht verdrängen. Es geht um **lokale Verarbeitung nach dem USB-Eingang**, nicht darum, wer über Funk zuerst sendet.

| Kandidat | Wo im Laptop sinnvoll | Entscheidung |
|---|---|---|
| FIFO + Rückstand anzeigen | Einfache Baseline für die Erfassung. | Zuerst messen. In `app.js` wartet die Leseschleife pro Zeile auf `capture()`, einschließlich Wiederholungen. Browser- und HTTP-Rückstand bei einer Störung getrennt prüfen. |
| Latest-value / coalescing | In der **Ansicht** pro Messkanal nur den aktuellen Zustand rendern, nicht jede Zwischenaktualisierung. | Erster Kandidat, falls die UI der Engpass ist. Rohjournal und Export bleiben vollständig; ältere/undatierte Werte dürfen einen jüngeren datierten Zustand nicht überschreiben. |
| Round Robin pro Quelle; bei ungleichen Größen Deficit Round Robin als Vergleich | Rein synthetischer Test der lokalen Hintergrund- oder Ansichtswarteschlange: fluten wenige Quellen die Anzeige? | Nur untersuchen, wenn die Baseline eine Schieflage zeigt. Normale und laute Quellen mit derselben Lastspur vergleichen; Fristquote pro Quelle auswerten. Kein Algorithmus wird allein wegen seines Namens gebaut. |
| Kleine Sammeltransaktionen | Nur für die lokale DB, wenn Messung tatsächlich Schreibwartezeit als Engpass zeigt. SQLite serialisiert Schreibtransaktionen. | Nicht zusammen mit UI-Änderungen testen. ACK erst nach Commit; Fehler des ganzen Batches, Wiederholung und stabile IDs ausdrücklich prüfen. Keine unbeschränkte Queue. |

Bei Überlast keine stillen Verluste im Journal. UI-Zusammenfassung und Journal getrennt halten. Fehlerpfad in `capture.js` und `app.js` beobachten, bevor wir die Leseschleife umbauen. **Abnahme:** Dieselbe Lastspur mit und ohne Änderung; eine Änderung bleibt nur, wenn sie den benannten Engpass verbessert, die Fehlermeldungen nicht verschlechtert und alle bisherigen Parser-, Export- und Replay-Tests bestehen.

**Simulierter Vergleich (28.11.2026, kein Messwert am Dienst):** Bei einer lauten Quelle (60 Ereignisse je 40-ms-Schub) und einer leisen Quelle direkt dahinter verliert FIFO die leise Quelle vollständig aus der Frist (0 %), während Round Robin und DRR sie im nächsten Zug bedienen (100 %). Latest-Value bleibt in der Frist und legt 6.960 Zwischenwerte zusammen. Die Quantumgröße begrenzt die Wartezeit: 1.000 B und 2.000 B reichten für die 20-ms-Frist, 4.000 B nicht mehr. Das ist ein Rechenmodell der Ansichtswarteschlange, keine Messung — deshalb bleibt der Code unverändert.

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

**Stand (28.11.2026):** Zeile 1 Software ist erledigt ([Bericht](nachweise/lasttest-fusion-all2-sollzeit.md)); Zeile 1 Hardware ist offen, weil kein Aufbau angeschlossen ist. Zeilen 2 und 3 sind offen: Sie setzen einen gemessenen Engpass bzw. eine zweite Person am Tisch voraus. Zeile 1 Hardware lässt sich nach Abschnitt 4 ohne Codeänderung nachholen.

### Quellen für die Entscheidungen

- [wrk2: Sollzeit statt tatsächlichem Start messen](https://github.com/giltene/wrk2) und [Python `perf_counter_ns`](https://docs.python.org/3/library/time.html#time.perf_counter_ns) — Messmethodik für den lokalen Dienst.
- [Age of Information: An Introduction and Survey](https://doi.org/10.1109/JSAC.2021.3065072) — Datenfrische ist nicht dasselbe wie die Latenz eines einzelnen Requests.
- [RFC 8290](https://www.rfc-editor.org/rfc/rfc8290.html) — Hintergrund zu fairen Warteschlangen; Referenz, keine Empfehlung zur Übernahme des ganzen Protokolls.
- [SQLite: Isolation](https://sqlite.org/isolation.html) und [FAQ: Transaktionen](https://sqlite.org/faq.html#q19) — warum mehr parallele SQLite-Writer allein das Problem nicht lösen.
- [Espressif: Strommessung und zusätzliche Verbraucher auf Dev-Boards](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-guides/current-consumption-measurement-modules.html) — warum wir den vollständigen Aufbau und nicht nur den Chip messen.
- [NIST SP 800-111: Storage Encryption](https://csrc.nist.gov/pubs/sp/800/111/final) — Schutz lokal gespeicherter Dateien und Wechseldatenträger.
