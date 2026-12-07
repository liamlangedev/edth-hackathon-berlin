# Implementierungsauftrag für Claude auf fusion-all

**Nachweisstand:** [nachweisstand.md](nachweisstand.md) (28.11.2026). Abgehakt ist nur, was dort einen Nachweis hat.

## Auftrag und Ergebnis

Entwickle den vorhandenen lokalen Prototyp zu einer überprüfbaren Plattform für einen zivilen Sensorversuch. Der durchgängige Ablauf umfasst erwartete Stationen erfassen, Daten aufnehmen, den Kenntnisstand auf einer geografischen Karte und in einer Liste zeigen, begründete Prüfschritte anbieten, Erfolg anhand vorher vereinbarter Kriterien feststellen und den Lauf an eine zweite Person übergeben.

Die Nutzerklärung fordert Karte, Topologie, grobe Positionsangaben, Vorschläge und eine nachvollziehbare Erfolgsprüfung. Die Erfolgseinheit ist eine Station, deren Informationen für den vereinbarten Nutzerauftrag brauchbar sind. Das Projektziel „viele günstige Stationen innerhalb eines Tages“ wird mit gezähltem Sollbestand, dokumentiertem Arbeitsaufwand und einem definierten Abnahmezeitpunkt überprüfbar.

Dieser Auftrag konkretisiert die Sensorplattform und diagnostische Hinweise. Die Winddrift- und Release-Zeitplanung ist bereits als Modul `src/wind.py` mit Tests und API umgesetzt (siehe unten und [Lokaler Start](local-platform.md)); eine technische Ausbringungs-, Ventil- oder Abwurfsteuerung liegt außerhalb dieses Arbeitsauftrags.

**Erster Nutzerauftrag als Arbeitsannahme:** Eine zweite Person übernimmt einen laufenden Sensorversuch. Sie erkennt, welche erwarteten Messstellen keine brauchbaren aktuellen Daten liefern, versteht den Ortsbezug und findet den jeweiligen Beleg. Diese Annahme ist nach einem Mentorengespräch zu aktualisieren. Die notwendige Datenhaltung und die Fehlerkorrekturen können schon vorher umgesetzt werden.

## Winddrift und Release-Zeitplanung (umgesetzt)

`src/wind.py` ist ein reines Standardbibliothek-Modul. Es liest eine öffentliche Höhenwindvorhersage (Open-Meteo, Druckflächen 1000/925/850/700/500 hPa), normalisiert sie in einen Profilvertrag mit Herkunft (Anbieter, Modell, Abrufzeit) und rechnet daraus:

- `simulate` – eine modellierte Boden- und Höhenspur (`float` auf einer Druckfläche oder `lift` mit Steigrate).
- `plan_release` – eine Auswahl von Start-/Release-Zeitpunkten, sortiert nach Abstand zum Zielpunkt, samt Empfindlichkeitsbreite aus einer **angenommenen** Windunsicherheit.

Der Netzzugriff liegt ausschließlich in `fetch_profile`. Modell und Tests laufen offline gegen das aufgezeichnete Profil `data/wind-forecast-sample.json`. Die Ausgabe ist Modellausgabe, keine Messung und keine garantiere Landeposition. Das Modul enthält keine Sende-, Ventil-, Abwurf- oder Störfunktion.

```bash
# Offline-Spur aus aufgezeichnetem Profil
python3 src/wind.py --profile data/wind-forecast-sample.json --mode float --float-level 850 --hours 2

# Release-Zeitpunkte für einen Zielpunkt (Live-Vorhersage)
python3 src/wind.py --lat 52.52 --lon 13.41 --target-lat 52.7 --target-lon 14.4 --hours 4
```

## Ausgangspunkt und Quellen im Repository

Dokumentationsstand vor diesem Auftrag ist `25322da`. Die Anwendung stammt aus `678462c`. Prüfe den tatsächlichen aktuellen Stand vor Änderungen.

| Bestand | Bedeutung für die Arbeit |
|---|---|
| `src/server.py` | Python-Standardbibliothek, lokaler HTTP-Dienst, SQLite, Ereignis- und Aufgabenannahme |
| `src/static/app.js` | Web Serial, Browserzustand, Stationsauswertung, Diagramm und Replay |
| `src/static/index.html`, `src/static/style.css` | Lokale Oberfläche |
| `src/test_server.py` | Bestehende Tests für Speicherung, Duplikate, Eingabeprüfung und Bearbeitungskonflikte |
| `.local/workspace.sqlite3` | Möglicher bestehender Nutzerbestand, von Git ausgeschlossen |
| [Produktidee](product-direction.md) | Ziel und ungeprüfte Produktannahmen |
| [Fusion-TODO](claude-fusion-plan.md) | Priorisierte Befunde, Kartenanforderungen und Vergleichsversuche |
| [Systemreview](platform-review.md) | Fehlerfolgen und bisherige Software-Reproduktionen |
| [Hardware-Übergabe](hardware-software-handoff.md) | Benötigte Firmwareinformationen und vorgeschlagenes JSON-Ausgabeformat |
| [Lokaler Start](local-platform.md) | Bisheriger Einstieg und API |

Beim erneuten Bestandsabgleich wurde [hardware/cc1101-433mhz bei c8d4a03](https://github.com/janburhoffAI/edth-hackathon-berlin/tree/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz) gefunden. Dort sind die direkte Sender-/Empfängerverbindung, USB-Ausgabe bei 115200 Baud und eine Beispielzeile dokumentiert. Der Sender verwendet `value` für seine auf 16 Bit begrenzte Laufzeit in Sekunden. Der Nutzer bestätigt den letzten Hardware-Commit als laufend. Claude kann die dokumentierte Ausgabe direkt anbinden. Einen echten Mitschnitt kann die Software beim Anschluss selbst erzeugen. Ein Sensorbeleg steht noch aus. Der aktualisierte Hardware-Übergabeauftrag benennt die fehlenden Angaben. Ein Softwarefixture erhält eine eigene Kennzeichnung und einen eigenen Testlauf.

## Architekturentscheidungen für diesen Auftrag

### Modulare Sensorplattform

Die Nutzerklärung nennt „Big Sound“ und ein Flammenmodul als erste Kandidaten aus dem vorhandenen Kit. Genaue Typen und Ausgänge sind offen. Der [gemeinsame Sensorauftrag](hardware-software-handoff.md#gemeinsamer-auftrag-für-modulare-sensoren) beschreibt die gemeinsame Arbeit mit dem Embedded-Verantwortlichen. Phase 1 berücksichtigt Modulinstanzen und Messkanäle. Phase 3 setzt die Beschreibungen, Wertearten und Statusangaben um.

- [x] Versionierte Fähigkeitsbeschreibungen mit Station, Modulinstanz, Messkanal, Datentyp, belegter Einheit und Herkunft speichern.
- [x] Eine generische Ansicht aus dem Profil erzeugen. Ein zweites unterstütztes Modul erhält seine Standarddarstellung aus derselben Schnittstelle.
- [x] Fehler, nicht angeschlossen, unbekannt, boolescher Schwellwert und gültiger numerischer Nullwert eindeutig behandeln.
- [x] Neue Nachrichtentypen und Wertearten in API und Parser einführen und vorhandene numerische Ereignisse weiterhin lesbar halten.
- [x] Einen vorläufigen Fähigkeitsimport dem verwendeten Firmware-/Profilstand zuordnen. Eine später übertragene Beschreibung liefert denselben fachlichen Zustand.
- [x] Erfolgsanforderungen an erwartete Modulinstanz und Messgröße binden. Ungeklärte Einheit und fehlende Beschreibung bleiben im Ergebnis sichtbar.

Die vorhandene Python-/SQLite-Anwendung bleibt der Einstieg. Erweiterungen werden entlang der beschriebenen Datenverantwortung vorgenommen. Eine lokale Kartenbibliothek kann sinnvoll sein, ihre Dateien müssen für den vereinbarten Offlinebetrieb verfügbar sein. Eine Entscheidung für Framework, Cloudbetrieb oder ein neues Datenbanksystem braucht einen konkreten Befund, den der vorhandene Aufbau nicht lösen kann.

Die Ereignishistorie ist die Grundlage. Dauerhafte Stations- und Kanalzustände werden im Server daraus abgeleitet. Journalpagination begrenzt die angezeigten Rohereignisse. Das Schließen eines Journalfensters verändert keinen bekannten Stationsbestand. Ein späterer Neuaufbau derselben Zusammenfassung muss aus den gespeicherten Daten und der dokumentierten Regelversion möglich sein.

Trenne fachliche Auswertung und Darstellung durch eine kleine reine Auswertungsfunktion mit explizitem Betrachtungszeitpunkt und Konfiguration. Gib ihr zuerst einen Testfall für Sollbestand, Ereignisse und Zeit. Extrahiere Logik aus `app.js`, wenn sie damit tatsächlich an einer Stelle definiert werden kann. Jede zusätzliche Datei braucht eine konkrete Verantwortung. Ein zweites Browsermodell mit anderen Frischeregeln würde erneut Abweichungen erzeugen.

## Datenmodell und Begriffe

Die folgenden Felder beschreiben den benötigten Vertrag. Ihre genaue SQLite-Darstellung darf an den vorhandenen Code angepasst werden. Dokumentiere Abweichungen vor der nächsten abhängigen Phase.

| Objekt | Erforderliche Bedeutung |
|---|---|
| Versuchslauf | Kennung, Name, Zweck, Modus, Start/Ende, Konfigurationsversion, Erfolgsanforderungen, beteiligte Rollen |
| Erwartete Station | Lauf, Stationskennung, Rolle, erwartet seit/bis, zuständige Rolle, erwartete Messkanäle und verfügbare Metadaten |
| Erfassungssitzung | Lauf, Adapterkennung, Aufnahmebeginn, bestätigte Unterbrechungen und Ende, letzter erfolgreich gespeicherter Eingang, bekannte Zeitbasis |
| Empfangsvorgang | Stabile Erfassungs-ID, serverseitige Reihenfolge, Adapter/Sitzung, Empfangs- und Speicherzeit, Rohdaten und Parserstatus |
| Quellenmeldung | Ursprüngliche Stationskennung, bekannte Neustart- und Nachrichtenkennung, Meldungstyp, bekannte Entstehungszeit und deren Qualität |
| Messkanal | Stationskennung, Kanalname und Einheit, letzter empfangener Wert, letzter verlässlich zeitlich eingeordneter Wert und ihre Belege |
| Positionsbeobachtung | Station, Koordinate oder benannter Gebietsbezug, Herkunft, Beobachtungszeit, Erfassungszeit, bekannte Unsicherheit und Beleg |
| Verbindungsbeleg | Gemeldete Endpunkte, Richtung, bekannter Beobachter, Beobachtungszeit oder deren Unbekanntheit, empfangene Meldung |
| Hinweis | Lauf, betroffener Gegenstand, Regel/Version, Zustand, Auslöser, Grenzwert, offene Information, Prüfschritt und Verlauf |
| Nutzerentscheidung | Frage, Begründung, Beleg, Verantwortlicher, Zeitpunkt, vorherige Version und Bedingung zur erneuten Prüfung |

### Migration und alte Aufzeichnungen

- [x] Datenbankschema versionieren und eine wiederholbar ausführbare Migration schreiben. Vor Eingriffen eine dokumentierte Sicherung erstellen. Ein abgebrochener Migrationsschritt darf beim nächsten Start keine halbfertigen Zuordnungen hinterlassen.
- [x] Bisherige Ereignisse einem als historisch erkennbaren Lauf zuordnen. Für unbekannte Adapter, Herkunft und Quellzeiten die Unbekanntheit erhalten. Frühere Rohdaten bleiben abrufbar.
- [x] Bestehende Stationskennungen auf unterschiedliche Schreibweisen prüfen. Ein abschließendes Leerzeichen ist heute möglich. Kollisionen erkennbar machen, bevor Kennungen zusammengeführt werden. Rohkennung und eine fachlich normalisierte Kennung sind verschiedene Angaben.
- [x] Bestehende `schemaVersion: 1`-Eingaben weiter annehmen. Zusätzliche Metadaten kompatibel ergänzen oder explizit versionieren. Das bisherige Funkpaketformat bleibt eine vom Hardware-Verantwortlichen zu bestätigende Eingabe.

### Empfang, Wiederholung und Duplikate

Ein erneuter HTTP-Versuch desselben Empfangsvorgangs verwendet dieselbe Erfassungs-ID. Zwei tatsächliche Empfänge desselben Quellenpakets erhalten unterschiedliche Erfassungs-IDs. Die ursprüngliche Nachrichtenkennung hilft zu erkennen, ob die Nutzinformation schon bekannt ist. Sie ersetzt keine Erfassungs-ID.

- [x] Bei Wiederholung derselben Erfassungs-ID mit gleichem Inhalt das bisherige Ergebnis liefern. Gleiche Erfassungs-ID mit abweichendem Inhalt als Konflikt behandeln.
- [x] Gültigkeitsbereich von Quellen-, Neustart- und Nachrichtenkennung dokumentieren. Fehlt eine belastbare Identität, die Qualität der Duplikaterkennung ausweisen.
- [x] Gleiche Quellenkennung mit widersprüchlicher Nutzlast im Log nachvollziehbar machen. Bisher markiert die Datenbank auch unterschiedliche Meldungstypen mit gleicher ID als Duplikat.
- [x] Ereignis und zugehörige Zustandsänderung in einer Transaktion verarbeiten. Gleichzeitige Annahme und verlorene HTTP-Antworten brauchen reproduzierbare Ergebnisse.

### Zeit und Messwerte

- [x] Bekannte Quellzeiten normalisiert mit Zeitzone speichern. Eine kompakte von Python akzeptierte Zeitdarstellung darf nicht zu `NaN` im Browser führen.
- [x] Empfangszeit, Speicherzeit und Entstehungszeit erhalten getrennte Bedeutung. Empfangsreihenfolge über persistierte IDs sichern. Eine monotone Uhr erhält einen Prozess-/Sitzungsbezug, bevor ihre Werte über Neustarts verglichen werden.
- [x] Für Alter expliziten Betrachtungszeitpunkt verwenden. Plausibilität einer Quellzeit prüfen und zweifelhafte Werte kenntlich machen. Bei unbekannter Quellzeit steht das Datenalter als unbekannt im Zustand.
- [x] Messwerte je Kanal verarbeiten. Einen neu empfangenen, zeitlich unbekannten Wert und den letzten zeitlich eingeordneten Wert getrennt abrufbar halten. Ein verspäteter älterer Wert verdrängt keinen jüngeren datierten Wert.
- [x] Leere Telemetrie und Heartbeats erzeugen keine Sensormessung. Teilmeldungen aktualisieren nur ihre tatsächlich enthaltenen Kanäle. Änderungen der Einheit und entfernte Kanäle benötigen eine ausdrückliche Bedeutung im Vertrag.
- [x] Altersgrenze pro Kanal im Lauf speichern. Offene Nutzeranforderungen sichtbar lassen. Einen voreingestellten Demo-Grenzwert als Arbeitsannahme kennzeichnen und im Export erhalten.

## Reihenfolge der Umsetzung

### Phase 1 · Verträge, Lauf und Sollbestand

**Dateien:** Zuerst `src/server.py`, passende Ergänzungen in `src/test_server.py`, danach die vorhandene HTML-/JS-Oberfläche.

- [x] Branch, SHAs, vorhandene Datenbank und lokale Änderungen feststellen. Die lokale Startanleitung auf dem aktuellen Stand prüfen.
- [x] Migration, Laufverwaltung und erwartete Stationen einschließlich Kanälen implementieren.
- [x] Für die Stationsübersicht Serverzustände bereitstellen. Erwartete stumme Stationen und unerwartete beobachtete Quellen sind erkennbar.
- [x] Einfache Liste mit Suche, Laufwahl und Detailansicht anbieten. Erwartung kann dokumentiert korrigiert werden, die frühere Fassung bleibt im Lauf nachvollziehbar.

**Abnahme:** A, B und C sind erwartet. A meldet sich nie. B liefert einmal. C liefert weiter. Nach 2.001 Ereignissen und einem Dienstneustart bleiben alle drei in der Übersicht. Eine unerwartete Quelle D ist als beobachtet und noch nicht zugeordnet sichtbar. Wiederholung der Migration ändert keine IDs und verliert keine Aufzeichnung.

### Phase 2 · Verlässliche Annahme und Erfassungszustand

**Dateien:** Ereignisannahme und Transaktionen in `src/server.py`, serielle Verarbeitung und Verbindungszustände in `src/static/app.js`.

- [x] Die beschriebenen Erfassungs- und Quellenkennungen implementieren.
- [x] Formatfehler, Schreibfehler und unterbrochene Verbindung mit unterschiedlichen Zuständen anzeigen. Bei fehlgeschlagenem Speichern eine gültige Meldung mit ihrer Identität erhalten.
- [x] USB-Daten zuerst an Zeilengrenzen aufteilen. Die Längenprüfung bezieht sich auf eine einzelne verbleibende Zeile. UTF-8-Zeichen über Blockgrenzen erhalten.
- [x] Serverantworten und Browserpolling mit begrenzten Wartezeiten behandeln. Nach einem Abrufausfall den zuletzt bestätigten Zeitpunkt sichtbar zeigen und bereits bekannte Daten weiter altern lassen.
- [x] Eine Erfassungslücke mit Beginn und bekannter oder offener Dauer protokollieren. Aussagen über fehlende Messungen berücksichtigen diese Lücke.

**Abnahme:** Ein Textstrom mit 1.100 kurzen Zeilen ergibt bei unterschiedlichen Leseblöcken dieselben Empfangsvorgänge. Eine zu lange Zeile und ein am Ende abgebrochener Datensatz haben einen erklärten Ausgang. Datenbank-Schreibausfall und eine verlorene Antwort nach Commit verfälschen weder Nutzlast noch Anzahl der Empfangsvorgänge. Zwei Browser dürfen nicht unbeabsichtigt dieselbe Aufnahme als zwei verschiedene reale Empfänge ausgeben, wenn sie denselben Adapter über denselben gemeinsamen Aufnahmeprozess beobachten.

### Phase 3 · Messkanäle, Zeit und überprüfbare Hinweise

**Dateien:** Auswertungslogik im Server oder einer tatsächlich benötigten Domain-Datei, Darstellung in den bestehenden statischen Dateien.

- [x] Den beschriebenen Kanalzustand und die deterministische Zeitbewertung implementieren.
- [x] Für erwartete Quelle ohne Empfang, veralteten Messkanal, unbekannte Quellzeit, Identitätskonflikt und Erfassungslücke je eine dokumentierte Regel ergänzen.
- [x] Hinweise nach Regel, Lauf und betroffenem Gegenstand bündeln. Erneute Auswertung aktualisiert den bestehenden Hinweis.
- [x] Jeden Hinweis mit Beleg, Zeit, Grenzwert, offener Information und einem konkreten Prüfschritt darstellen. Ein Nutzer kann den Beleg direkt öffnen.
- [x] Bestätigung durch einen Nutzer und Behebung durch neue Daten getrennt protokollieren. Ein manuell bestätigter Hinweis kann fachlich weiter bestehen.

**Abnahme:** Heartbeat während einer Messpause, Duplikate, Teilmeldungen, fehlende Quellzeit, drei Sekunden vorgehende Quellzeit und die Folge „neuer datierter Wert → unbekannte Zeit → älterer datierter Wert“ sind abgedeckt. Leere Telemetrie stellt keine Messstelle erfolgreich. Eine Pause erzeugt einen fortlaufenden Hinweis mit Historie. Ungeklärte Zeitbasis oder Erfassungslücke erlaubt keine sichere Entwarnung.

### Phase 4 · Geografische Karte und beobachtete Verbindungen

**Dateien:** Positionsspeicherung/API im Server, Kartenansicht in den vorhandenen statischen Dateien, lokal benötigte Kartenassets mit dokumentierter Herkunft.

- [x] Positionsbeobachtungen mit Herkunft, Zeit und Genauigkeitsangabe speichern und importieren. Manuelle Eingaben und vorhandene externe Schätzungen sind nachvollziehbar beschriftet.
- [x] Koordinaten auf Typ und Wertebereich prüfen. Unbekannte Position und gültige Nullkoordinaten unterscheiden.
- [x] Karte, Stationsliste und Ereignisdetail miteinander verknüpfen. Alte Positionen tragen ihren damaligen Zeitpunkt. Unbekanntheit bleibt über die Liste auffindbar.
- [x] Gemeldete Verbindungen mit Richtung, Beobachter soweit bekannt, Zeit und öffnendem Ereignisbeleg anzeigen. Betrachtungszeitpunkt und Konfiguration bestimmen, welche Historie sichtbar ist.
- [ ] Bei vielen Markern gruppieren und Suche/Filter erhalten. Kartenhintergrund für den vereinbarten zivilen Ausschnitt offline nutzbar machen. Quelle und Nutzungsbedingungen der Kartendaten dokumentieren. *Offen: Gruppierung, Suche und Fehlerzustand umgesetzt; ein Offline-Kartenausschnitt mit Lizenz liegt noch nicht vor (siehe local-platform.md).*
- [x] Positionsqualität als Eingang für die Erfolgsprüfung verfügbar machen. Welche Genauigkeit genügt, wird pro Nutzerauftrag festgelegt. Eine externe grobe Schätzung trägt ihre Herkunft und bekannte Unsicherheit.

**Abnahme:** Eine Station ohne Position, eine mit alter manueller Position und eine mit bestätigter aktueller Position erscheinen mit korrektem Kenntnisstand. Ein späteres Positionsupdate ändert keinen früheren Replay-Zeitpunkt. Verbindungslinien öffnen ihre tatsächlichen Ereignisse auch jenseits der jüngsten Journalzeilen. Ohne Internet bleiben die vereinbarte Karte und die Stationsliste nutzbar. Ein fehlender Kartenhintergrund hat einen sichtbaren Fehlerzustand.

### Phase 4b · Winddrift in Karte und Planung

**Dateien:** `src/wind.py` (fertig), `src/server.py` (`GET /api/wind`, `POST /api/flight-plan`, fertig), `src/static/app.js` und `src/static/index.html` (Oberfläche), `data/wind-forecast-sample.json` (Offline-Profil, fertig). Spezifikation und Datenverträge stehen im [Fusion-Plan, Abschnitte 4.4/4.5 und F6](claude-fusion-plan.md#44-wind-profile-contract).

- [x] Startpunkt wählen, Ziel setzen, Modus (`float`/`lift`), Druckfläche und Ankunftszeit einstellen.
- [x] Modellierte Spur als Linie auf der Karte zeichnen, mit einem dauerhaften Hinweis `MODELLED — NOT A MEASUREMENT`, Quelle, Modell und Abrufzeit.
- [x] Kandidaten-Release-Zeitpunkte mit Fehlabstand und Empfindlichkeitsbreite als sortierte Liste zeigen.
- [ ] Ohne Netz auf das aufgezeichnete Profil aus `data/` zurückfallen und dies sichtbar machen, statt still zu scheitern. *API-Rückfall getestet; Banner in der Oberfläche nicht im Browser ausgelöst.*
- [x] Eine Driftausführung als eigenes Artefakt halten; sie darf gemessene Stationen, Verbindungen oder Messwerte nicht verändern.
- [ ] Eine modellierte Spur mit einem tatsächlich verfolgten Flug oder einer belegten Referenztrajektorie vergleichen und die Abweichung protokollieren. Vorher bleibt die Genauigkeit ungeprüft. *Offen: keine Referenztrajektorie.*

**Abnahme:** Dasselbe aufgezeichnete Profil ergibt in CLI, API und Oberfläche dieselbe Spur. Bei abgeschaltetem Netz verwendet die Oberfläche das aufgezeichnete Profil und zeigt dessen Herkunft. Die Karte zeigt Spur und Release-Fenster mit Modellkennzeichen. Eine Driftausführung ändert keinen gemessenen Zustand. Eine größere angenommene Windunsicherheit verbreitert die Breite, eine kleinere verengt sie.

### Phase 5 · Nutzbarkeit und Erfolg eines Versuchs

**Dateien:** Laufanforderungen und Ergebnisberechnung im Server, Ergebnisübersicht in der Anwendung.

- [x] Vor Versuchsbeginn erwartete Stationen, erforderliche Messkanäle, zulässiges Alter, gegebenenfalls Ortsanforderung und Abnahmezeitpunkt erfassen.
- [x] Ergebnisse pro Station mit einzelnen belegten Kriterien darstellen. Mindestens „erfüllt“, „nicht erfüllt“ und „unbekannt“ unterstützen. Eine fachliche Anforderung mit unbekanntem Ergebnis verhindert eine vollständige Abnahme.
- [x] Fehlende Erfassung und fehlende Quelle für die Ergebnisinterpretation unterscheidbar machen. Ein unbekanntes Ergebnis im Gesamtbericht erhalten.
- [x] Gesamtzahlen gegen den Sollbestand berechnen. Unerwartete Quellen separat zeigen. Ein zusätzlich gefundener Knoten verbessert nicht automatisch den Anteil erfüllter erwarteter Messstellen.
- [x] Zeit bis zur ersten nutzbaren Messstelle und bis zum vereinbarten Gesamtergebnis ausweisen, soweit der Lauf diese Informationen belegt. Arbeitsaufwand, Vorbereitungszeit und Ausgaben dokumentierbar machen.
- [x] Erfolgsanforderungen versionieren. Nachträglich geänderte Grenzen erscheinen als neue Bewertung mit Bezug auf die verwendete Fassung.

**Abnahme:** Drei erwartete Stationen liefern jeweils vollständige aktuelle Daten, nur einen Heartbeat beziehungsweise eine zeitlich unklare Messung. Das Ergebnis nennt die Unterschiede und die offene Information. Ein geänderter Betrachtungszeitpunkt kann Messungen veralten lassen. Der Bericht nennt Nenner, Zähler, Zeitpunkt und Kriterienfassung. Ein Lauf mit null nutzbaren Stationen bleibt ein darstellbares Ergebnis.

### Phase 6 · Historie, Export, Replay und Wiederherstellung

- [x] Journal mit stabiler Pagination und direktem Ereignisabruf ergänzen. Neue Eingänge erhalten Fokus, geöffnete Details und den untersuchten Ausschnitt.
- [x] Zusammenfassungen und Journal aus derselben fachlichen Logik ableiten. Abrufantworten in ihrem Versions-/Zeitbezug prüfen, bevor sie einen jüngeren Browserstand ersetzen.
- [x] Export mit konsistenter Datenbankgrenze, Laufkonfiguration, Sollbestand, Positionshistorie und expliziter Auswahl zusätzlicher Projektnotizen erstellen.
- [x] Exporte nach Umfang begrenzen oder stückweise schreiben/lesen. Unterstützte Exporte müssen wieder geöffnet werden können. Die bisherige Grenze von 20 MB mit dem Exportverhalten abgleichen.
- [x] Replay-Zeit über den gesamten Lauf einschließlich ereignisloser Phasen wählen lassen. Belegversion, Konfiguration und Quellenzeiten erhalten.
- [x] Im Replay klar benennen, ob „Exportieren“ das geöffnete Archiv oder den aktuellen lokalen Lauf exportiert.
- [x] Import vollständig prüfen, bevor vorhandener nutzbarer Stand verändert wird. Teilfehler haben einen sichtbaren Ausgang.

**Abnahme:** Ein Lauf mit einer letzten Meldung bei Sekunde 5 kann bei Sekunde 40 ausgewertet werden. Derselbe Zeitpunkt ergibt nach Export und Wiederherstellung dieselben Stations-, Kanal-, Positions- und Erfolgszustände. Ein Export jenseits der bisherigen Importgrenze sowie eine beschädigte Datei sind abgedeckt. Die offene Live-Aufnahme wird beim Betrachten eines Archivs als eigener Zustand geführt.

### Phase 7 · Schichtwechsel und Teamentscheidungen

- [x] Aufgaben mit Lauf oder betroffener Station verknüpfen, wenn dieser Bezug vorhanden ist. Frage, Verantwortlicher, Beleg und nächster Prüfschritt sind in der Detailansicht erreichbar.
- [x] Bei wesentlichen Entscheidungen frühere Fassung und Änderungsgrund erhalten. Optimistische Versionsprüfung weiter verwenden.
- [x] Übergabebericht mit Sollbestand, letzter bestätigter Aufnahme, offenen Hinweisen und Zuständigkeiten erstellen. Im Export personenbezogene Teamnotizen gesondert auswählbar machen.
- [x] Einen tatsächlichen Wiederherstellungs- und Übernahmeablauf dokumentieren. Zugang zum Laptop und zur Anwendung gehört in die Anleitung.

**Abnahme:** Eine zweite Person startet mit einer kurzen Anleitung und beantwortet ohne mündliche Hilfe, welche erwarteten Messstellen fehlen, welche letzte Messung brauchbar war, welche Zeitspanne unbekannt ist und wer den offenen Prüfschritt übernimmt. Durchführung und Hilfeversuche werden protokolliert. Bei fehlender Testperson bleibt die Nutzungsabnahme offen, die implementierte Software erhält ihren eigenen Nachweisstand.

### Phase 8 · Vergleich und Tageslauf

- [ ] Dieselbe Diagnoseaufgabe mit sortierter Liste und mit Karte/Hinweisen untersuchen. Gleich schwere Fälle und wechselnde Reihenfolge verwenden. *Offen: Protokoll in vergleichsversuch.md, keine Testpersonen.*
- [ ] Vorhandene Software anhand der Vergleichsquellen im Fusion-TODO auf dieselbe Aufgabe prüfen. Tatsächlich notwendige Integrationsarbeit mitrechnen. Fehlende Zugriffsmöglichkeit dokumentieren. *Schreibtischprüfung in vergleichsversuch.md; praktischer Versuch mit CC1101 nicht möglich (Meshtastic/MeshMonitor setzen LoRa voraus).*
- [x] Softwarelast anhand eindeutiger synthetischer IDs durchspielen. Referenzgerät, Rate, Laufzeit, Verzögerungen, fehlende IDs, Exportgröße und Ressourcenverbrauch protokollieren.
- [ ] Den echten Lauf mit realen Daten durchführen, wenn Hardwareübergabe und Testperson verfügbar sind. Anzahl, Dauer und Umgebung genau angeben. *Offen: Hardwareübergabe und Testperson fehlen.*
- [ ] Vorbereitungsstunden, Nutzerhilfe, Übernahmeaufwand und tatsächlich nutzbare Messstellen zusammen auswerten. Das Tagesziel nur anhand des vereinbarten Zeitfensters bewerten. *Offen: Felder vorhanden, keine echten Daten.*

**Abnahme:** Der Abschlussbericht zeigt richtige Diagnosen, falsche Entwarnungen, benötigte Hilfe, Zeit und Aufwand für die verglichenen Abläufe. Die Entscheidung lautet begründet „weiter ausbauen“, „auf die nachgewiesene Integrationslücke begrenzen“ oder „Annahme verwerfen“. Offene Nutzertests und echte Laufdaten bleiben sichtbar.

## Vorgeschlagene API-Erweiterung

Diese Routen sind Entwurfsziele. Prüfe die vorhandenen Aufrufer, bevor du sie umsetzt. Übernommene Routen und Verhalten in `local-platform.md` dokumentieren.

| Zugriff | Verantwortung |
|---|---|
| Lauf anlegen, lesen, konfigurieren | Versuch, Sollbestand und Konfigurationsversion |
| Stationen je Lauf lesen/ändern | Erwartete und beobachtete Quellen mit Bearbeitungskonflikten |
| `POST /api/events` | Bisherige Eingaben plus nachvollziehbare Erfassungsmetadaten |
| `GET /api/state` | Bisherigen Antwortvertrag während der Umstellung erhalten |
| Zusammenfassung je Lauf und Betrachtungszeit | Dauerhafter Stations-/Kanalzustand und Kriterienergebnis |
| Journal je Lauf mit Cursor, Ereignis anhand ID | Begrenzte Suche und direkter Rohdatenbeleg |
| Positionen je Station mit Betrachtungszeit | Herkunft und Historie der Positionsbeobachtungen |
| Hinweise lesen und bearbeiten | Regeln, Belege, Zustände und nachvollziehbarer Verlauf |
| Export/Import je Lauf | Konsistente Sicherung und Wiederherstellung |

Serverfehler und Konfigurationskonflikte brauchen verständliche Meldungen und dokumentierte Statuscodes. Behauptete Identitäten innerhalb eingehender Daten und der tatsächlich bekannte Erfassungsweg bleiben unterscheidbar. Der vorhandene lokale Zugriffsschutz wird bei API-Erweiterungen mitgeführt. Eine breitere Netzwerkfreigabe braucht einen dafür ausgelegten Anschluss und Schutz der gespeicherten Daten.

## Arbeitsweise und Bericht je Phase

Arbeite die Phasen in ihrer fachlichen Reihenfolge ab. Wenn ein Hardwaredetail fehlt, dokumentiere es mit der minimal benötigten Rückfrage und implementiere die davon unabhängigen Teile weiter. Ein fehlender Sensor verhindert die Abnahme echter Sensorwerte, aber nicht die Korrektur von Datenhaltung, Zeitbewertung oder Replay.

Für jede Phase festhalten, welche Nutzersituation jetzt funktioniert, welche Dateien geändert wurden, welche tatsächlichen Prüfungen erfolgreich waren und welche Integration offen ist. Vor einer Änderung einen konkreten Regressionstest für den zu behebenden Fehler formulieren. Für die Oberfläche die normalen Bedienwege prüfen. Wenn Browserzugriff fehlt, diese Grenze ausdrücklich angeben und die visuelle Abnahme offen lassen.

Checkboxen werden erst nach dem jeweiligen Nachweis abgehakt. Der Code ist nur dann als integriert zu melden, wenn er vom dokumentierten Startbefehl aus erreichbar ist. Ein echtes Hardwareergebnis braucht einen echten protokollierten Lauf.

## Einstiegsprompt für Claude

> Lies `CLAUDE.md`, diesen Implementierungsauftrag, `docs/claude-fusion-plan.md`, `docs/platform-review.md` und den vorhandenen Code. Prüfe Branch und lokale Änderungen. Implementiere zunächst Phase 1 mit Migration, Versuchslauf, Sollbestand und dauerhafter Stationsliste. Verwende den bestehenden lokalen Python-/SQLite-Einstieg und erhalte Aufzeichnungen und bisherige API-Aufrufer. Prüfe den Drei-Stationen-Fall sowie 2.001 Ereignisse und Neustart. Bearbeite danach die folgenden Phasen mit ihren Abnahmekriterien. Halte ungeprüfte Hardware- und Nutzerannahmen sichtbar. Liefere lauffähigen Code, tatsächliche Prüfungen und einen aktualisierten Nachweisstand. Rückfragen sollen nur abhängige Arbeit aufhalten. Fortschritt ist eine nutzbare und überprüfte Funktion im normalen Anwendungsablauf.
