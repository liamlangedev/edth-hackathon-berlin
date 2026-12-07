# Nachweisstand fusion-all (28.11.2026)

Ausgangsstand `aab4c7b` (Branch `fusion-all`, sauber, keine lokale Datenbank im Checkout). Umgesetzt nach [claude-implementation-handoff.md](claude-implementation-handoff.md). Alle Prüfungen nutzen temporäre Datenbanken und künstliche Eingaben. **Sie belegen Softwareverhalten, keine Hardware und keine Nutzbarkeit für fremde Personen.**

## Prüfbefehle und Ergebnis

| Prüfung | Ergebnis |
|---|---|
| `python -m unittest discover -s src -p "test_*.py"` | 72 Tests OK beim Stand von `fusion-all`; auf `fusion-all2` **98** Tests OK (26 zusätzlich: Sollzeitmessung, Fristquote, Datenalter, Fehlerpfad und Messartefakt-API in `src/test_measurement.py`) |
| `node --test src/test_capture.cjs src/test_measurement_ui.cjs` | 13 + **8** Tests OK (Zeilenteilung, CC1101-Parser, Zustellung; Urteil, Summen und Datenalter der Messansicht) |
| `python src/loadtest.py …` | Berichte in [nachweise/](nachweise/); Sollzeitmessung: [lasttest-fusion-all2-sollzeit.md](nachweise/lasttest-fusion-all2-sollzeit.md) |
| Browser (headless Chrome, Puppeteer, Port ≠ 8765, Temp-DB, Testlauf) | 76 von 78 skriptgesteuerten Prüfungen bestanden; die zwei Abweichungen waren Fehler im Prüfskript (Leerzeichen im Textvergleich; erwartete „Failed to load resource“-Meldungen aus den absichtlichen Offline-/409-/400-Fällen). Keine JS-Ausnahmen. Zusätzlich eigene Sichtprüfung von Übersicht, Karte und Hinweisen |

## Je Phase

### Phase 1 · Verträge, Lauf und Sollbestand

**Funktioniert jetzt:** Läufe mit versioniertem Sollbestand; erwartete stumme Stationen bleiben sichtbar, unerwartete Quellen erscheinen als „nicht zugeordnet“; Liste mit Suche/Filter/Detail; Korrektur des Sollbestands mit Grund, frühere Fassung abrufbar.
**Dateien:** `src/domain.py` (neu), `src/store.py` (neu), `src/server.py`, `src/static/*`.
**Nachweis:** `test_three_expected_stations_survive_2001_events_and_restart` (A/B/C + 2.001 Ereignisse + Neustart + unerwartete Quelle D), `test_schema1_migration_with_backup_history_and_idempotence`, `test_interrupted_migration_leaves_schema1_intact`, `test_expectation_correction_is_versioned_and_conflict_checked`.

### Phase 2 · Verlässliche Annahme und Erfassungszustand

**Funktioniert jetzt:** Erfassungssitzungen, stabile `captureId`, Wiederholung ohne Doppelspeicherung, Konflikt bei abweichendem Inhalt, getrennte Zustände für Format-/Schreibfehler/Verbindungsabbruch, Zeilenteilung vor Längenprüfung, UTF-8 über Blockgrenzen, begrenzte Wartezeiten und Sequenzschutz beim Polling, abgeleitete Erfassungslücken, ein Adapter = eine lebende Sitzung.
**Dateien:** `src/store.py`, `src/server.py`, `src/static/capture.js` (neu), `src/static/app.js`.
**Nachweis:** `test_capture.cjs` (1.100 Zeilen bei 7 Blockgrößen, überlange und abgebrochene Zeile, verlorene Antwort, Schreibausfall, Ablehnung), `test_capture_id_retry_conflict_and_two_real_receptions`, `test_concurrent_retries_of_one_capture_id_store_once`, `test_database_write_failure_returns_503_and_retry_stores_once`, `test_second_window_cannot_capture_the_same_adapter`, `test_capture_gap_is_derived_and_blocks_all_clear`. Browser: USB-Ablauf mit nachgebildetem Web-Serial-Port.
**Offen:** Echter ESP32/CC1101 am USB (nicht angeschlossen). Ein vom Browser unabhängiger Aufnahmeprozess existiert nicht. Die Doppelerfassung desselben Adapters verhindert der Dienst über die Sitzungssperre.

### Phase 3 · Messkanäle, Zeit und überprüfbare Hinweise; modulare Sensoren

**Funktioniert jetzt:** Kanalzustand mit letztem empfangenen und letztem datierten Wert, Zeitqualität (`reported`/`ahead`/`implausible-*`/`unknown`), Regeln `expected-silent`, `channel-stale`, `channel-status`, `source-time-unknown`, `source-time-doubtful`, `identity-conflict`, `sequence-reset`, `position-outdated`, `link-historical`, `unexpected-source`, `capture-gap` mit Beleg, Grenzwert, offener Information und Prüfschritt; gebündelter Hinweisverlauf; Bestätigung getrennt von Behebung. Schema 2 mit Fähigkeitsbeschreibungen, Modulinstanzen, Wertearten und Status. Dokumentierte CC1101-Textausgabe wird direkt geparst.
**Nachweis:** `Phase3ChannelsTimeHints`, `Phase3TimeContract`, `Phase3ModularSensors`, `CounterResetWithoutBootId`, `IncrementalEvaluation` (inkrementelle = vollständige Auswertung über 400 gemischte Ereignisse).
**Offen:** Reale Sensormodule („Big Sound“, Flammenmodul) und ihr Profil. Beispielprofil ist als Platzhalter gekennzeichnet.

### Phase 4 · Geografische Karte und beobachtete Verbindungen

**Funktioniert jetzt:** Positionsbeobachtungen mit Herkunft, Zeit, Genauigkeit; gültige Nullkoordinate; benanntes Gebiet; Rückblick nutzt nur damals erfasste Positionen; SVG-Karte mit Gitter, Maßstab, Zoom/Pan, Clustering, Verbindungen mit Belegöffnung, Liste „Stationen ohne Position“.
**Nachweis:** `Phase4MapAndLinks` (sechs Tests), Browserprüfung.
**Offen:** Offline-Kartenhintergrund. Mechanismus und Fehlerzustand sind umgesetzt und getestet. Ein Ausschnitt muss vereinbart und mit Lizenzangabe unter `data/map/` abgelegt werden. Clustering mit Hunderten Markern ist nicht gemessen.

### Phase 4b · Winddrift in Karte und Planung

**Funktioniert jetzt:** Drift-Artefakte (`POST /api/drift-runs`) mit Kennzeichen `MODELLED — NOT A MEASUREMENT`, Herkunft, Warnung bei entferntem Startpunkt, Rückfall auf das aufgezeichnete Profil bei fehlendem Netz; Darstellung als gestrichelte Modellschicht mit Kandidatenliste.
**Nachweis:** `test_same_track_in_cli_api_and_drift_artifact` (CLI = API = Artefakt), `test_drift_never_changes_measured_state`, `test_sensitivity_band_follows_assumed_error`, `test_offline_falls_back_to_recorded_profile_visibly`, Browser mit aufgezeichnetem Profil.
**Offen:** Rückfall-Banner in der Oberfläche nur implementiert, nicht im Browser ausgelöst. Vergleich mit einer real verfolgten Flugbahn: Bis dahin ist die Modellgenauigkeit ungeprüft.

### Phase 5 · Nutzbarkeit und Erfolg

**Funktioniert jetzt:** Kriterien pro Station (`met`/`not_met`/`unknown`) mit Begründung und Beleg; Zähler/Nenner/Zeitpunkt/Kriterienfassung; unerwartete Quellen getrennt; erste/alle nutzbar; Aufwand/Kosten im Lauf; Versionierung der Kriterien.
**Nachweis:** `Phase5Success` (vier Tests inkl. drei Stationen voll/Heartbeat/undatiert, null nutzbare Stationen, neue Kriterienfassung, Einheitenabweichung).
**Wichtige Folge für den CC1101-Aufbau:** Die Quelle hat keine UTC-Zeit. Jede Messung bleibt „Zeit unbekannt“, und eine Abnahme „frisch“ ist dann nicht möglich (Ergebnis `unknown`). Siehe Rückfrage 4 in der [Hardware-Übergabe](hardware-software-handoff.md#minimale-rückfragen-an-hardwarefirmware).

### Phase 6 · Historie, Export, Replay und Wiederherstellung

**Funktioniert jetzt:** Journal mit stabilem Cursor, Suche, Direktabruf; gestreamter Export aus einem Lesestand; Import prüft vollständig, bevor geschrieben wird, und legt ein schreibgeschütztes Archiv an; Schema-1-Exporte werden angenommen; Betrachtungszeitpunkt frei über den ganzen Lauf; Exportschaltfläche benennt den Lauf; Teamnotizen nur auf Wunsch.
**Nachweis:** `Phase6HistoryExportReplay` (Wiederherstellung bei Sekunde 40 identisch, Export > 20 MB, halbe und fehlerhafte Datei ohne Änderung, Schema-1-Import, Lesestand, Pagination, Teamnotizen).

### Phase 7 · Schichtwechsel und Teamentscheidungen

**Funktioniert jetzt:** Aufgaben mit Lauf/Station/Beleg/nächstem Schritt; Historie aller Fassungen mit Grund (in der Oberfläche Pflicht bei Entscheidungen); Übergabebericht (JSON/Markdown) mit Sollbestand, letzter Erfassung, unbekannten Zeitspannen, offenen Hinweisen, Zuständigkeiten.
**Nachweis:** `test_decision_history_and_handover_report`, [uebergabe-anleitung.md](uebergabe-anleitung.md).
**Offen:** Nutzungsabnahme mit einer zweiten Person (keine Testperson). Laptopzugang in der Anleitung muss das Team eintragen.

### Phase 8 · Vergleich und Tageslauf

**Erledigt:** Softwarelast (Gerät: Windows 11, Intel 12 CPUs, Python 3.12.5):

| Lauf | Ergebnis |
|---|---|
| 100 Stationen, 50/s, 60 s | 3.000/3.000 gespeichert, p95 37 ms, Zusammenfassung 0,18 s |
| 1.000 Stationen, Ziel 150/s, 60 s | 9.000/9.000 gespeichert, **nur 117/s erreicht**, p95 201 ms, max 4,0 s (SQLite-Schreibsperre) |
| Tageslauf 144.000 + 1.500 Ereignisse, 50/s | 145.500/145.500, p95 40 ms; Zusammenfassung erster Abruf 1,8 s, danach 0,045 s; Export 70 MiB in 22 s; Import 34 s bei 364 MiB Python-Spitze |

Zwei Befunde aus dem Lasttest wurden behoben: Ein 1.000-Stationen-Sollbestand passte nicht in 64 KiB (jetzt 4 MiB für Lauf/Konfiguration), und die Duplikatprüfung durchsuchte ohne `(identity, run_id)`-Index den ganzen Lauf (vorher 55 ms, jetzt 7,6 ms pro Ereignis bei 144.000 Ereignissen; ohne den Fix fiel die Rate auf 12/s, eine ID ging verloren).

**Offen:** Liste-gegen-Karte-Versuch und echter Lauf (Protokolle in [vergleichsversuch.md](vergleichsversuch.md)). Fremdsoftware ist mit CC1101 nicht praktisch vergleichbar (LoRa-basiert), Schreibtischprüfung dokumentiert.

### Phase 8b · Sollzeit, Fristquote und Datenalter (`fusion-all2`, 28.11.2026)

Der Lasttest misst nicht mehr nur die HTTP-Antwort ab tatsächlichem Beginn, sondern eine geplante Sollzeit je Ereignis auf einer monotonen Uhr. Startverzug, Bestätigung und Sollzeit sind getrennt; die Fristquote teilt die rechtzeitigen IDs durch **alle angebotenen**. Zustände: `confirmed`, `failed`, `not-started` — keine ID verschwindet aus der Statistik. `storedAt` des Dienstes bleibt bewusst unbenutzt, weil es vor der Schreibtransaktion gesetzt wird.

| Profil (Linux, 8 CPUs, Python 3.12.3, 4 Worker, je 3 × 60 s, DB je Lauf neu) | Ergebnis |
|---|---|
| 100 Stationen, 50/s | 9.000/9.000 bestätigt und gespeichert, 0 fehlend, **100 % in 250 ms**, Start p95 0,2 ms, ACK p95 9,6–9,8 ms |
| 100 Stationen, 150/s | 27.000/27.000, 0 fehlend, **99,98 % in 250 ms**, ACK p95 9,1–11,2 ms, Sollzeit max bis 0,55 s |
| 1.000 Stationen, 50/s | 9.000/9.000, 0 fehlend, **100 % in 250 ms**, ACK p95 9,1–9,8 ms, Zusammenfassung 0,80–0,82 s |
| 1.000 Stationen, 150/s | 27.000/27.000, 0 fehlend, **99,98–100 % in 250 ms**, ACK p95 8,5–11,4 ms |
| 1.000 Stationen, 150/s, Schübe à 25 | 27.000/27.000, 0 fehlend, **99,66–99,82 % in 250 ms**, Startverzug p95 86–90 ms, Sollzeit p95 112–117 ms |

Weitere Befunde:

- **Datenalter:** Kanäle ohne brauchbare Quellzeit erscheinen als `time-unknown` mit `ageS = null` und werden nicht als 0 s gezählt (`test_undated_channel_shows_unknown_age_instead_of_zero`). Nach dem Nachlauf gemessenes Alter der datierten Kanäle: p50 3,0 s / p95 3,9 s (100 Kennungen) und p50 12,1 s / p95 21,1 s (1.000 Kennungen bei 50/s).
- **Mengen:** rund 257 B je Ereignis, bei 150/s etwa 38,7 kB/s angeboten und 32,7 kB/s gespeichert; Export 4,45 MiB in 1,3–1,9 s, Import 2,2–2,4 s, Zusammenfassung über 9.000 Ereignisse rund 1,0 s.
- **Fehlerpfad (Tests, nicht am Live-Aufbau):** verlorene Antwort nach erfolgreicher Speicherung und temporärer Schreibfehler ergeben mit derselben `captureId` genau eine Zeile; eine nicht verfügbare Datenbank antwortet 503 und speichert nichts; eine offene Zustellung bleibt als `failed` sichtbar, bis der Wiederholungsversuch sie bestätigt.
- **Warteschlange:** FIFO, Latest-Value, Round Robin und DRR sind nur **simuliert** verglichen. FIFO verliert eine leise Quelle hinter einem Schub aus der Frist, RR/DRR nicht; die Messung am Dienst zeigt aber keine Schieflage zwischen Stationen, deshalb wurde `app.js` nicht geändert.
- **Im Dashboard:** Tab **Messung** zeigt den zuletzt veröffentlichten Lauf (Kennzahlen, Lauftabelle mit Urteil je Profil, Datenalter, beide Simulationsblöcke) mit der Kennzeichnung `SYNTHETISCH`. Quelle ist das Artefakt aus `POST /api/measurements` (Schema 3, Tabelle `measurements`); `loadtest.py --publish http://127.0.0.1:8765` schreibt es. Fehlt ein Artefakt, nennt der Tab den Befehl statt Zahlen zu erfinden. Nachweis: `MeasurementApiTests` (5 Tests: speichern/lesen/Neustart, Ablehnung ungültiger und zu großer Artefakte, Publish aus dem Lasttest, Migration Schema 2 → 3) und `src/test_measurement_ui.cjs` (8 Node-Tests für Urteil, Summen, unbekanntes Alter).
- **Grenzen:** Loopback-HTTP ohne Browser-Latenzmessung, USB, Sensor oder Funk; Hintergrundlast des Rechners nicht kontrolliert; Simulationsblöcke sind Rechenmodelle. Bericht: [nachweise/lasttest-fusion-all2-sollzeit.md](nachweise/lasttest-fusion-all2-sollzeit.md).

**Offen:** echter USB-Eingang mit Lücke und Wiederanlauf, Strommessung, Kaltwechsel, geschützte Exportübergabe, Prüfung durch eine zweite Person ([Arbeitsplan](fusion-all2-plan.md#0--stand-der-umsetzung-28112026)).

## Bekannte Grenzen

- Der Import lädt die Datei vollständig in den Speicher (Grenze 512 MiB). Ein Tagesexport braucht etwa das Fünffache seiner Größe an Arbeitsspeicher.
- Über 117 Ereignisse/s schaffte der Dienst auf dem Windows-Laptop des ersten Laufs nicht (ein Schreibvorgang pro HTTP-Anfrage). Auf Linux hielt der Sollzeit-Lasttest 150 angebotene/s ohne fehlende IDs; das ist kein Beleg für andere Rechner, andere Ereignisgrößen oder Dauerlast.
- Die erste Zusammenfassung eines großen Laufs nach dem Dienststart dauert länger (1,8 s bei 144.000 Ereignissen). Danach wird inkrementell gerechnet. Rückblicke auf frühere Zeitpunkte rechnen immer vollständig.
- Projektion der Karte ist für einen Versuchsbereich ausgelegt, nicht für kontinentale Ausschnitte.
- Teile der Servertexte sind englisch (Winddrift-Annahme aus `wind.py`).
