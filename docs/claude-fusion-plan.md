# Erste Software-Etappe — `fusion-all`

**Direkter Implementierungsauftrag für den nächsten Claude:** [claude-implementation-handoff.md](claude-implementation-handoff.md). Er führt den aktiven TODO in acht aufeinander aufbauende Softwarephasen mit Datenverträgen, betroffenen Dateien, Migration und Abnahmefällen über. Der Einstieg im Repository ist [CLAUDE.md](../CLAUDE.md).

**Aktualisierung vom 28. November 2026.** Die [aktuelle Produktidee](product-direction.md) umfasst das große, kostengünstige Mesh, den vorgeschlagenen Mechanismus und die gemeinsame Plattform. Dieser Plan beschreibt die erste Software-Etappe für Datenannahme und Beobachtbarkeit. Die [Hardware-/Software-Übergabe](hardware-software-handoff.md) definiert den nächsten gemeinsamen Anschluss. Sender-/Empfängerfirmware und ein serielles Ausgabebeispiel sind inzwischen auf `hardware/cc1101-433mhz` bei `c8d4a03` gefunden. Der Nutzer bestätigt den letzten Hardware-Commit als laufend. Die Software kann die dokumentierten Ausgabezeilen direkt anbinden und beim Anschluss selbst aufzeichnen.

**Purpose:** Build one offline platform that combines real ESP32/CC1101 tabletop nodes, a geographic station view, a packet-observability dashboard, actual sensor modules, recorded bench runs, and evidence-backed diagnostic suggestions. These are implementation goals with an explicit verification status for each feature.

**Read first:** [`product-direction.md`](product-direction.md) and [`hardware-software-handoff.md`](hardware-software-handoff.md). This plan is focused on actual hardware and actual data; no mock nodes or sensor values in the live product.

**Scope:** Bench network observability: packets actually received, freshness, parsing, node/link evidence, real connected sensors, logs, and optionally isolated software-only analysis fixtures. It additionally covers a **wind-layer drift module** (`src/wind.py`): a public pressure-level wind forecast becomes a modelled balloon ground track and a search for the release time that reaches a wanted area. It does not cover operational EW/jamming resistance, low observability, electronic attack, tactical coverage/placement or targeting. The drift module reports a modelled track with a stated sensitivity band; it is never a guarantee of a landing or drop position, and its input is public forecast output, not a measurement.

## Lokaler Implementierungsstand

`src/server.py` und `src/static/` enthalten die erste lauffähige Laptop-Plattform. [Startanleitung und API](local-platform.md) beschreiben USB-Rohzeilenannahme, strukturierte Ereignisse, SQLite, Stations-/Sensoransicht, gemeldete Pfade, Export/Replay und Aufgaben/Entscheidungen. Die Umsetzung deckt Teile von F1, F2, F3 und F5 ab. Die jeweiligen Hardware-Gates bleiben offen, bis der tatsächliche Firmwarestand angeschlossen und geprüft wurde. Die nachfolgenden Checkboxen bezeichnen die ursprünglichen vollständigen Meilensteine.

## Aktiver Software-TODO und Realitätscheck

**Ergänzung zur modularen Plattform:** [Gemeinsamer Sensorauftrag für Embedded und Software](hardware-software-handoff.md#gemeinsamer-auftrag-für-modulare-sensoren). Erste genannte Kitmodule sind „Big Sound“ und ein Flammenmodul. Ziel sind versionierte Fähigkeitsbeschreibungen, eindeutige Modulinstanzen und generische Sensoransichten. Die exakten Modulvarianten und Ausgänge müssen am vorhandenen Kit festgestellt werden.

Stand 28. November 2026, geprüft gegen `678462c`. Für die Softwareplanung beginnt die Arbeit hier. Die Meilensteine F0–F7 weiter unten beschreiben den ursprünglichen Entwurf. Das [Systemreview](platform-review.md) dokumentiert elf Befunde im Code. Die folgenden Aufgaben verbinden die Befunde mit der Frage, ob ein Betreiber überhaupt einen Grund hat, dieses System zu wählen.

### Produkturteil für das Mentorengespräch

**Weiterverfolgen als begrenzten Pilotversuch.** Ein örtliches Team könnte davon profitieren, innerhalb eines Tages eine Liste erwarteter Stationen in einen überprüften Dienst zu überführen und den Betriebsstand an die nächste Schicht zu übergeben. „Überprüft“ braucht eine Bedeutung für den Nutzer. Bei einer Messstation wäre das ein verwertbarer Wert mit eindeutigem Bezug zum Messort. Bei Kommunikation wäre es eine konkrete Meldung, die am vorgesehenen Endpunkt angekommen ist. Der heutige Prototyp kann eingehende Ereignisse speichern. Wer die Plattform am Ende des Tages übernimmt und was diese Person damit entscheiden muss, bleibt offen.

**Die Neuheit des Gesamtprodukts ist offen.** Für günstige Offlinenachrichten, Sensorübertragung, Netzansichten und zeitweilig bereitgestellte Kommunikationsnetze gibt es enge Vorbilder. Das reduziert das technische Grundrisiko, erhöht aber die Beweislast für zusätzliche Software. Die mögliche Eigenleistung liegt im Arbeitsablauf über Vorbereitung, Inbetriebnahme und Übergabe. Ein Vorteil des vorgeschlagenen Bereitstellungsverfahrens braucht einen eigenen Vergleich auf Ebene des erreichten Dienstes. Die gesichteten Quellen tragen keine Aussage über die Neuheit des Mechanismus.

### Vergleich mit realen Vorhaben und verfügbarer Software

| Vergleich und Art des Belegs | Was die Quelle tatsächlich trägt | Konsequenz für Fusion |
|---|---|---|
| **Project OWL / DuckLink**, ziviler Pilot, Puerto Rico, 2019 | IBM beschreibt kleine günstige Netzknoten. Teilnehmende konnten auf ihren Smartphones ein englisches oder spanisches Formular ausfüllen. Testmeldungen erschienen auf dem Rechner des Teams. Das ist der engste gefundene Vergleich für Knoten, Nutzerzugang und gemeinsame Meldungsübersicht. [IBM-Pilotbericht, S. 40](https://ibmorg-public.s3.us-east.cloud-object-storage.appdomain.cloud/responsibility/reports-and-policies/Corporate%20Responsibility/IBM-2018-CRR.pdf) | Das Team sollte zeigen können, wie eine Person den Dienst entdeckt, eine konkrete Information eingibt und wer sie entgegennimmt. Aus dem Pilotbericht gehen weder eure erreichbare Stationszahl noch ein Kostenvorteil hervor. |
| **Meshtastic und MeshMonitor**, dokumentierte Produktfunktionen | Meshtastic bietet dezentrale Textnachrichten und Umwelttelemetrie. MeshMonitor dokumentiert selbst gehostete Ansichten für Nachrichten, Quellen, Telemetrie und Topologie. Das ist eine funktionale Referenz. Für euren Versuch liegen keine Vergleichsmessungen und kein bestätigter direkter Anschluss eures Datenformats vor. [Meshtastic](https://meshtastic.org/docs/introduction/) · [Telemetrie](https://meshtastic.org/docs/configuration/module/telemetry/) · [MeshMonitor](https://meshmonitor.org/) | Vor einem weiteren Eigenbau denselben Diagnoseauftrag mit einer bestehenden Oberfläche versuchen. Integrationsaufwand separat erfassen. Wenn sich die Lücke mit einem kleinen Adapter schließen lässt, ist der Adapter ein eigenständiges, günstigeres Produktergebnis. |
| **smarter**, deutsche Feldübung bei Paderborn, 2017 | Das BBK berichtet, dass Teilnehmende im simulierten Infrastrukturausfall per Smartphone Lebenszeichen und Hilferufe übermittelten. In der Auswertung standen Hilfe anfordern, Informationen erhalten und Nachrichten austauschen im Mittelpunkt. Die Veröffentlichung von 2018 beschreibt zugleich die damalige Lücke zur Nutzung auf gewöhnlichen Geräten. [BBK, Bericht zur Feldübung](https://smarter-projekt.de/wp-content/uploads/2018/02/02_2018_PM_AbschlusskonferenzsmarterBerlin.pdf) | Ein erfolgreicher Technikversuch kann an der Benutzerschnittstelle enden. Testpersonen sollen mit dem tatsächlich vorgesehenen Endgerät und den tatsächlich verfügbaren Vorbereitungen starten. Ein Entwickler, der den Demo-Laptop bedient, beantwortet diese Frage nicht. |
| **FloodNet NYC**, öffentlich zugänglicher Messdienst | Das Projekt veröffentlicht städtische Hochwassermessungen für Anwohner, Organisationen, Verwaltung und Forschung. Es weist ausdrücklich darauf hin, dass Schneefall die Messwerte beeinflussen kann. Die Daten können also frisch sein und dennoch eine andere Ursache haben, als die Oberfläche nahelegt. [FloodNet NYC](https://www.floodnet.nyc/) | Für eine Sensoranwendung braucht jeder Wert neben Alter und Einheit einen brauchbaren Ortsbezug und eine fachliche Bedeutung. Bei hoher Ortsunsicherheit können Ergebnisse auf Quartiersebene noch brauchbar sein, eine Aussage über eine bestimmte Straße bleibt offen. Die nötige Genauigkeit bestimmt der Nutzerauftrag. |
| **LoRaWAN / The Things Network**, dokumentierte Referenzarchitektur | In der üblichen Architektur empfangen Gateways Meldungen und ein Server führt mehrfache Empfänge zusammen. Viele Sensorquellen können also prinzipiell eine gemeinsame Anwendung speisen, ohne dass jede Station als Mesh-Relais mitwirkt. [Architektur](https://www.thethingsnetwork.org/docs/lorawan/architecture/) | Bei periodischen Sensordaten ist die direkte Erfassung über ein Gateway eine faire Vergleichsvariante. Eine Verbesserung wäre ein größerer Anteil nutzbarer Messreihen bei gleichem Arbeitsbudget. Direkte Kompatibilität mit dem heutigen Aufbau ist ungetestet. |
| **Kommunikationsversorgung nach Katastrophen**, Betreibererfahrung der ITU | Die ITU beschreibt vorbereitete Ausrüstung und Einsätze innerhalb der ersten 24 bis 48 Stunden nach einer Anfrage. Für Nicaragua nennt sie auch Schulung vor Ort. „Ausrüstung entsandt“ und „Dienst für den ersten Nutzer verfügbar“ sind unterschiedliche Zeitpunkte. [ITU Disaster Response](https://www.itu.int/en/ITU-D/Emergency-Telecommunications/Pages/Response.aspx) | Das Tagesziel braucht einen vereinbarten Anfang und eine Abnahme durch den Nutzer. Vorbereitungsstunden, vorhandene Infrastruktur und Übergabe separat ausweisen, damit Vergleichswerte interpretierbar bleiben. |
| **Loon**, tatsächlicher zeitweiliger Kommunikationsdienst und später eingestelltes Geschäft | X berichtet von bereitgestellter Konnektivität nach den Katastrophen 2017 in Peru und Puerto Rico. Trotz technischer Erfolge wurde das Vorhaben beendet. X nennt den langen und riskanten Weg zur wirtschaftlichen Tragfähigkeit. Das System bot Konnektivität aus der Luft und ist ein wirtschaftlicher Vergleich mit anderem technischen Aufbau. [Rückblick des Betreibers](https://x.company/projects/loon/) | Ein gelungener Tag erklärt noch nicht, wer die wiederkehrende Arbeit bezahlt. Erfasst zusätzlich Stunden für Vorbereitung, Einweisung, Auswertung und Übergabe. Ein Stückpreis beantwortet die Beschaffungsfrage des Betreibers nur teilweise. |

Die Quellen umfassen Betreiberberichte, Herstellerdokumentation, eine Übung und einen Pilotversuch. Ein dokumentiertes Feature belegt Verfügbarkeit. Eine Feldübung belegt einen Ablauf unter den angegebenen Bedingungen. Eine Überlegenheit des Fusion-Prototyps folgt erst aus einem eigenen Vergleich. Preise, erreichbare Reichweiten, Marktanteile und ein erzielter Tagesdurchsatz wurden hier nicht erhoben.

### Vor dem Mentorengespräch und unmittelbar danach

- [ ] **Nutzer, Betreiber und Entscheider getrennt benennen.** Wer braucht eine Meldung, wer richtet den Dienst ein, wer übernimmt ihn am Folgetag, wer stellt Personal oder Budget? Einen vergangenen zivilen Vorfall samt bisheriger Lösung und tatsächlicher Wartezeit protokollieren. **Abnahme:** Der Mentor kann die Beschreibung korrigieren und eine Tätigkeit benennen, die dadurch schneller oder verlässlicher würde.
- [ ] **Den ersten Dienst auswählen.** Bei Menschenkommunikation lautet ein möglicher Auftrag „Entnahmestelle meldet fehlende Kisten an die Koordination und erhält eine nachvollziehbare Rückmeldung“. Bei Sensorbetrieb lautet er „zweite Schicht erkennt, für welche vereinbarten Messstellen aktuelle brauchbare Werte fehlen“. Diese Beispiele sind Vorschläge. **Abnahme:** Ein primärer Auftrag, zulässige Wartezeit und Folgen einer falschen grünen Anzeige sind schriftlich vereinbart.
- [ ] **Die notwendige Verbindung klären.** Reicht lokaler Informationsaustausch? Braucht der Vorgang eine Leitstelle außerhalb des lokalen Netzes, ein bestehendes Fachsystem, Telefonie oder Internetzugriff? **Abnahme:** Beide Endpunkte und die Systemgrenze sind benannt. Falls der wichtigste Dienst eine externe Verbindung voraussetzt, trägt ein rein lokaler Demonstrator diesen Produktanspruch nicht.
- [ ] **Die Alternative des Betreibers aufnehmen.** Fragen, wie derselbe Vorgang heute bewältigt wird, wie lange er dauert und wer bei Fehlern eingreift. Ein vorbereiteter lokaler Zugang, eine einfache Liste oder vorhandene Software können je nach Auftrag genügen. **Abnahme:** Ein konkret verfügbarer Vergleich mit dokumentierten Voraussetzungen. Ein ausgefallenes oder mangels Zugang ungeprüftes Vergleichssystem bleibt ausdrücklich als solches im Versuchsbogen.
- [ ] **Die Verteilungsannahme widerlegbar machen.** Einheit für Erfolg ist eine abgenommene Station mit verwertbarer Information am vereinbarten Bezugspunkt. Erfasst je Versuch erwartete, dokumentiert bereitgestellte, jemals gehörte und am Ende nutzbare Stationen. **Abnahme:** Ein schneller Aufbau mit vielen unbrauchbaren Messstellen kann schlechter abschneiden als ein kleinerer, vollständig nutzbarer Aufbau.
- [ ] **Zielwerte vor dem Versuch festhalten.** Zulässige Fehlklassifikationen, maximale Zeit bis zur ersten Nutzeraufgabe, gewünschte Betriebsdauer, Personalstunden und Ausgaben gemeinsam festlegen. **Abnahme:** Kurzes datiertes Entscheidungsprotokoll einschließlich der Beobachtung, bei der das Team die Produktidee verkleinern oder verwerfen würde. Mentorenaussagen und eigene Annahmen haben getrennte Felder.

### P0 · Daten, aus denen Menschen falsche Schlüsse ziehen

- [ ] **Sollbestand dauerhaft speichern.** F2/F3. Eine Station, die nie meldet, hat heute keine Zeile. Eine bekannte Station fällt nach 2.000 fremden Ereignissen aus der Übersicht. Pro Lauf erwartete Quellen und Messkanäle hinterlegen, Empfangsfenster nur für das Journal verwenden. **Abnahme:** A ist erwartet und stumm, B pausiert, C sendet weiter. Alle drei bleiben nach 2.001 Ereignissen und einem Neustart samt letztem belegtem Empfang auffindbar. [Server](../src/server.py#L155) · [Auswertung](../src/static/app.js#L39)
- [ ] **Ausfall der Aufzeichnung sichtbar halten.** F1/F2. Scheitert der Abruf von `/api/state`, bleibt der vorherige Bildschirm samt grünem Wert stehen. Im Softwareversuch stand nach 60 Sekunden bei einer Frischegrenze von 15 Sekunden weiterhin `FRESH` neben einem Fehlerbanner. **Abnahme:** Die Oberfläche lässt den letzten bestätigten Stand mit Zeitstempel erkennen, altert bekannte Messungen weiter und zeigt den Ausfall der Erfassung getrennt von der Quellenaktivität. Nach Wiederanlauf bleibt eine unbekannte Zeitspanne als solche sichtbar. [Aktualisierung](../src/static/app.js#L164)
- [ ] **Jüngste Messung pro Kanal erhalten.** F2/F4. Die Folge „bekannte Quellzeit → unbekannte Quellzeit → ältere bekannte Quellzeit“ kann den neuesten eingeordneten Wert überschreiben. Temperatur und Spannung verdrängen sich bei Teilmeldungen ebenfalls. **Abnahme:** Ein neuer Spannungswert lässt die Temperatur mit ihrem ursprünglichen Alter stehen. Das Journal enthält alle drei Zeitfälle. Die Station zeigt die zuletzt empfangene Meldung und den letzten verlässlich datierten Wert je Kanal.
- [ ] **Einen frischen Umschlag von einer frischen Messung unterscheiden.** F2/F4. Eine zeitlich frische Telemetriemeldung mit leerem `readings` erhält heute ein grünes Badge. Eine später empfangene Kopie setzt den Ankunftszeitpunkt an der ursprünglichen Quellen-ID hoch. **Abnahme:** Eine frische Leermeldung, ein Duplikat und der Heartbeat eines Beobachters erzeugen keine neue Messung. Die Anzeige nennt, welche Meldung am Laptop ankam und ob sie eine neue Beobachtung der Quelle belegt. [Stationsanzeige](../src/static/app.js#L45)
- [ ] **Schreibfehler von Formatfehlern unterscheiden.** F1. Eine fehlgeschlagene Speicherung löst heute den Versuch aus, eine gültige Zeile als Parserfehler zu speichern. Für einen erneuten Übertragungsversuch die Erfassungs-ID der ursprünglichen Zeile behalten. **Abnahme:** Je ein Test für ungültiges Format, vorübergehend nicht schreibbare Datenbank und verlorene Antwort nach erfolgreichem Commit. Nach Wiederholung existiert genau ein Erfassungsvorgang für dieselbe Eingabe, während zwei echte Empfangsvorgänge derselben Nachricht als zwei Empfänge erhalten bleiben. [Browserannahme](../src/static/app.js#L283) · [SQLite](../src/server.py#L80)
- [ ] **Lauf und Herkunft nachweisbar machen.** F1/F5. Dieselbe Datenbank sammelt mehrere Sitzungen. USB, lokale HTTP-Eingabe und persistierter Altbestand lassen sich aus dem Mode-Titel nicht unterscheiden. **Abnahme:** Zwei getrennte Testläufe mit gleichen Stationsnamen, ein manueller Test und ein Neustart. In jeder Detailansicht stehen Lauf, Erfassungsweg, Empfangszeit und Ereignis-ID. Softwarefixtures verwenden einen eigenen Lauf. Ein neu geöffneter Browser zeigt, ob gerade eine Aufnahme läuft.
- [ ] **USB-Blöcke nach Zeilen verarbeiten.** F1. Im Softwareversuch brach ein einzelner Lesevorgang mit 1.100 gültig begrenzten Textzeilen zu je 30 Zeichen plus Zeilenende vor dem ersten POST ab. Geprüft wird die Gesamtlänge vor dem Trennen der Zeilen. **Abnahme:** Derselbe Datenstrom in beliebig kleinen oder großen Leseblöcken ergibt dieselben 1.100 Rohereignisse. Eine tatsächlich überlange oder am Ende unvollständige Zeile hat einen eigenen nachvollziehbaren Ausgang. [Leseschleife](../src/static/app.js#L325)
- [ ] **Zeitvertrag einmal für API, Anzeige und Replay festlegen.** F1/F2/F5. Python akzeptierte im Test `20250103T120000+00:00`, die Anzeige lieferte dafür `NaN s alt`. Eine um drei Sekunden vorgehende Quelle wurde ebenfalls angenommen. **Abnahme:** Gleichwertige Zeitangaben werden vor Speicherung normalisiert oder mit nachvollziehbarem Fehler abgewiesen. Fehlende oder zweifelhafte Zeit ergibt „Alter unbekannt“. Ein Test umfasst Zeitzonen, eine springende Hostuhr, gleiche Quellzeit bei verschiedenen Werten und eine verspätete Meldung. Eine Empfangsreihenfolge bleibt rekonstruierbar. [Validator](../src/server.py#L34) · [Anzeige](../src/static/app.js#L75)

### P1 · Reproduzierbarer Betrieb und Diagnose

- [ ] **Identität und Widersprüche definieren.** Leerzeichen am Ende von `station-A ` passieren die Prüfung und werden als andere Station gespeichert. Gleiche Quelle, Neustartkennung und Nachrichten-ID unterdrücken dagegen auch eine zweite Nutzlast, wenn die Inhalte abweichen. **Abnahme:** Regeln für Normalisierung, Namenskollision und ID-Gültigkeit festlegen. Zwei identische Lieferungen, widersprüchliche Inhalte und ein legitimer Neustart liefern drei unterscheidbare Befunde. [Validator](../src/server.py#L16) · [Duplikaterkennung](../src/server.py#L80)
- [ ] **Historische Pfade lesbar machen.** Der Graph übernimmt gemeldete Kanten so lange, wie irgendein passendes Ereignis im Fenster liegt. Die Kante kann zu einem Beleg außerhalb der jüngsten 200 sichtbaren Journalzeilen führen. **Abnahme:** Nutzer öffnen die ursprüngliche Meldung direkt anhand der ID. Zeitpunkt, Richtung, Beobachter oder dessen unbekannte Identität sind sichtbar. Bei Stille altert der letzte Beleg unabhängig vom Fremdverkehr. [Graph und Journal](../src/static/app.js#L59)
- [ ] **Neuaufbau der Oberfläche begrenzen.** Der Browser lädt alle zwei Sekunden bis zu 2.000 Ereignisse und ersetzt Journal und Aufgabenliste vollständig. Das stört die Person, die gerade ein Ereignis untersucht. **Abnahme:** Während neue Ereignisse eingehen, bleiben geöffnete Details, Fokus und Auswahl erhalten. Eine verspätete Antwort auf einen früheren Abruf setzt den jüngeren Stand nicht zurück. Abrufgröße und Antwortzeit im Testbericht ausweisen.
- [ ] **Lange Stille abspielbar machen.** Im Replay bewegt sich die Uhr nur auf Ereignisse. **Abnahme:** Eine 60-Sekunden-Aufnahme mit der letzten Meldung bei Sekunde 5 und 15 Sekunden Frischegrenze lässt sich auch bei Sekunde 40 ansehen. Die dort sichtbaren Werte und Qualitätszustände stimmen beim erneuten Öffnen auf einem zweiten Laptop überein. Grenzwert und Laufende gehören zum Export.
- [ ] **Das richtige Archiv exportieren.** Im reproduzierten Fall war im Replay „Archiv“ zu sehen. „Exportieren“ lud die Live-Datenbank samt aktuellem Arbeitsstand herunter. **Abnahme:** Die Aktion bezeichnet ihre Datenquelle und ihren Zeitraum eindeutig. Ein Export des geöffneten Archivs enthält ausschließlich dessen Daten. Projektnotizen und Verantwortliche sind beim Teilen eines reinen Messprotokolls separat wählbar. [Export](../src/static/app.js#L210) · [API](../src/server.py#L163)
- [ ] **Größere Läufe wiederherstellbar machen.** Der Export ist unbegrenzt, der Browser-Import endet bei 20 MB. Schon das synthetische Beispiel im Review mit 8.000 Rohzeilen lag darüber. **Abnahme:** Unterstützte Aufnahmen lassen sich vollständig wieder einlesen oder als klar bezeichnete Teilarchive exportieren. Bei unvollständiger Datei bleibt der vorherige nutzbare Stand erhalten. Eine Sicherung wird auf einer zweiten leeren Installation tatsächlich wiederhergestellt.
- [ ] **Einen konsistenten Exportstand auswählen.** Ereignisse und Aufgaben werden für den Export über getrennte Datenbankabfragen gelesen. Bei laufender Erfassung oder Bearbeitung kann ein gemischter Zeitpunkt entstehen. **Abnahme:** Der Export nennt seine zeitliche Grenze bzw. letzte eingeschlossene ID und verwendet einen konsistenten Lesestand. Eine zeitgleiche neue Meldung erscheint genau auf einer Seite der Grenze.
- [ ] **Tageslast und den blinden Fleck bei Stille messen.** Bei 100 Quellen mit einer Meldung pro Minute entstehen rechnerisch 144.000 Ereignisse in 24 Stunden. Die heutigen 2.000 Zeilen decken bei gleichmäßiger Rate 20 Minuten ab. Ein aktiverer Teilnehmer verkürzt diesen Ausschnitt für alle. **Abnahme:** Auf dem bezeichneten Laptop Normalbetrieb, kurze Lastspitzen und längere Pause mit synthetischen IDs durchspielen. Erwartete, gespeicherte, doppelte und fehlende IDs, Verzögerung bis zur Anzeige, Datenbank-/Exportgröße und Speichermaximum ausweisen. Den späteren echten Tageslauf gesondert protokollieren.
- [ ] **Bedeutung und Qualität einer Messung vereinbaren.** Ein frischer Zahlenwert kann die falsche Messgröße beschreiben. Für einen ausgewählten Sensortyp Einheit, Bezugspunkt, Qualitätsvermerk und maximal nutzbares Alter mit dem Anwender festhalten. **Abnahme:** Eine Umstellung der Einheit, ein fehlender Ortsbezug und eine fragliche Beobachtung bleiben bei Export und Replay erkennbar. Der Nutzer kann zeigen, welche der drei Angaben seine Entscheidung ändern würde.
- [ ] **Positions- und Wetteransicht an einer Nutzerfrage prüfen.** Eine grobe Position kann für die Zuordnung zu einem Gebäude unbrauchbar sein und für die Beschriftung eines größeren Gebiets genügen. **Abnahme:** Einen anonymen zivilen Beispieldatensatz mit bekannter Referenz und dokumentierter Unsicherheit vorlegen. Eine zweite Person ordnet ihn der zulässigen Gebietsebene zu. Eine Wetteransicht kommt nur in den Pilotumfang, wenn dieselbe Person den konkreten Nutzen, den Zeitbezug und eine geeignete Quelle benennen kann.
- [ ] **Schichtwechsel und Entscheidungen testen.** Eine Entscheidung kann heute mit leerer Begründung geschlossen werden. `version` erkennt parallele Bearbeitung, der alte Inhalt wird überschrieben. **Abnahme:** Ein zweites Teammitglied kann aus dem gespeicherten Stand den letzten verlässlichen Messzeitpunkt, eine offene Störung, die zuständige Rolle und den Grund für die letzte Entscheidung nennen. Bei zentralen Produktentscheidungen bleiben Beleg, Datum und frühere Fassung abrufbar. [Speicherung](../src/server.py#L110)

### Vergleichsversuche und Entscheidung über den nächsten Ausbau

| Versuch | Ablauf und Beobachtung | Entscheidung anhand des Ergebnisses |
|---|---|---|
| **1. Fremde Person am ersten Tag** | Nutzer startet ohne mündliche Hilfe mit derselben kurzen Anleitung in beiden Varianten. Erfasst Zeit bis zur ersten vollständig abgeschlossenen Aufgabe, nötige Hilfe und Fehlinterpretationen. Bei Kommunikation eine harmlose Statusmeldung mit identifizierbarem Empfänger einsetzen. | Kommt die Nachricht nur auf dem Laptop des Entwicklers an, ist der Empfang getestet. Eine Endnutzer-Demo benötigt den nachgewiesenen Empfang am vereinbarten Ziel. |
| **2. Dashboard gegen einfache Liste** | Zwei gleich schwere Testläufe mit vorab bekanntem Sollbestand. Eine Quelle fehlt, eine liefert einen alten Wert verspätet, eine liefert fortlaufend. Personen beginnen abwechselnd mit Liste oder Dashboard. Antworten vor Einsicht ins Rohprotokoll aufschreiben. | Zeitvorteil, richtige Diagnose und gefährliche „alles in Ordnung“-Fehlurteile gemeinsam bewerten. Bei gleicher Qualität und gleichem Aufwand bleibt die Liste der Standard. |
| **3. Vorhandene Software gegen Eigenentwicklung** | Für Kurznachrichten Meshtastic, für Betriebsübersicht MeshMonitor als Referenzen wählen. Zugang, Konfiguration, notwendige Datenübersetzung und Einarbeitung je Variante separat dokumentieren. Wo kein gemeinsames Eingabeformat vorhanden ist, identische Aufgaben mit funktional vergleichbaren Testdaten durchführen und die Einschränkung benennen. | Löst bestehende Software den Kernauftrag mit akzeptablem Aufwand, Eigenentwicklung auf die nachgewiesene Integrationslücke begrenzen. Verhindert fehlende Vergleichsausrüstung den Versuch, bleibt die Überlegenheit offen. |
| **4. Zeit und Kosten bis zum nutzbaren Dienst** | Vor dem Lauf Startpunkt, Sollbestand, Ende und Gültigkeitsdauer vereinbaren. Wandzeit bis zum ersten Nutzererfolg und bis zur vereinbarten Zahl gleichzeitig nutzbarer Stationen getrennt erfassen. Vorarbeit, Einweisung, Fehlversuche, Betreuung und Schichtwechsel in Personenstunden ausweisen. | Effektive Kosten je abgenommener Station und pro erfolgreichem Nutzerauftrag mit gleicher Rechengrundlage vergleichen. Bei null Erfolgen stehen Gesamtkosten und null Erfolge im Bericht. Ein kleiner Versuch erlaubt noch keine Hochrechnung auf einen Tag mit vielen Teilnehmern. |
| **5. Übergabe und Wiederanlauf** | Nach einer dokumentierten Pause übernimmt eine andere Person mit exportiertem Lauf und Anleitung. Sie muss erwartete Quellen, letzte bestätigte Meldung, bekannte Erfassungslücke und offene Aufgaben finden. | Kann nur der Entwickler eine Lücke erklären, bleibt die Software ein Entwicklungswerkzeug. Gelingt die Aufgabe reproduzierbar, ist der nächste zivile Pilot mit einem tatsächlichen Betreiber begründet. |

**Auswahl für den nächsten PR:** Zuerst Sollbestand pro Lauf und eine durchsuchbare Stationsliste. Danach Erfassungszustand und Messwertauswahl. Parallel kann ein Teammitglied die Nutzeraufgabe und den Vergleichsablauf mit den Mentoren vereinbaren. Erst nach diesen Schritten lohnt sich die Entscheidung über weitere Dashboardansichten. Die bestehenden fünf automatisierten Backendtests liefen beim Review erfolgreich. Die zusätzlichen Grenzfälle wurden mit temporärer SQLite-Datenbank und der echten JavaScript-Logik mit nachgebildetem DOM, USB-Leser und Uhr untersucht. Die Feldberichte beschreiben fremde Projekte. Ein eigener Nutzertest, Vergleichslauf und ganztägiger Einsatz stehen aus.

### Geografische Karte, Topologie und begründete Hinweise

Die gewünschte Oberfläche zeigt reale geografische Positionen und empfangene Verbindungsbelege zusammen. Eine Station ist auf der Karte auswählbar. Ihre Detailansicht erklärt Herkunft und Zeitpunkt ihrer Position, ihre Messkanäle, den letzten erfassten Empfang und die zugehörigen Rohereignisse. Daneben bleibt eine Liste für erwartete Stationen mit unbekannter Position verfügbar. Die folgenden Punkte konkretisieren die Klarstellung des Nutzers zur Kartenansicht.

- [ ] **Position als eigene Beobachtung speichern.** Station, Breitengrad, Längengrad, Zeitpunkt, Herkunft und bekannte Genauigkeit gehören zusammen. Herkunft kann eine dokumentierte manuelle Eingabe, ein Import oder eine tatsächliche Positionsmeldung sein. Validierung weist unvollständige Koordinaten und Werte außerhalb gültiger Bereiche zurück. **Abnahme:** Eine Station mit unbekannter Position bleibt in der Liste. Eine Koordinate von null ist eine gültige Koordinate und erhält dieselbe Prüfung wie andere Werte. Für den Vergleich mit älteren Aufnahmen bleibt die Positionshistorie verfügbar.
- [ ] **Herkunft und Alter direkt zeigen.** Für eine manuelle Position steht „manuell erfasst“, für eine historische Position der damalige Beobachtungszeitpunkt und für eine unbestätigte Schätzung ihre Grundlage. Bei fehlender Genauigkeitsangabe steht „Genauigkeit unbekannt“. **Abnahme:** Eine Person kann vor dem Öffnen des Rohlogs unterscheiden, ob sie die aktuelle Position kennt oder einen alten Stand betrachtet. Ein Genauigkeitsradius wird nur gezeigt, wenn dessen Bedeutung durch die Quelle geklärt ist.
- [ ] **Karte und Topologieliste gemeinsam bedienen.** Auswahl einer Station hebt ihre gemeldeten Verbindungen und ihre Einträge in der Liste hervor. Auswahl einer Kante öffnet die zugrunde liegenden Ereignisse. **Abnahme:** Eine Verbindung mit zwei bekannten Positionen ist geografisch zuordenbar. Bei unbekannter Position eines Endpunkts bleibt der Verbindungsbeleg über die Liste auffindbar. Die Beschriftung erklärt, wann die Linie beobachtet wurde und welcher Beobachter bekannt ist.
- [ ] **Zeitpunkt der Karte festlegen.** Liveansicht und Replay verwenden jeweils denselben gewählten Zeitpunkt für Stationsposition, Messwert und Verbindungsbeleg. Ein Export erhält die zugehörigen Positionsdaten. **Abnahme:** Eine später erfasste Position erscheint erst ab ihrem dokumentierten Zeitpunkt im Replay. Die Wiederholung eines früheren Laufs behält den ursprünglichen Ortsbezug.
- [ ] **Offline-Kartengrundlage vorbereiten.** Vor Wahl eines Kartendienstes klären, welcher Ausschnitt offline gebraucht wird, welche Nutzungsbedingungen für Speicherung gelten und wie Quellenangaben sichtbar bleiben. Geografische Daten können auf dem Laptop gespeichert sein. Der erfolgreiche Abruf einer Onlinekarte allein erfüllt die Offlineanforderung nicht. **Abnahme:** Mit abgeschaltetem Internet sind der vereinbarte Ausschnitt, Stationen und Datenbelege nutzbar. Bei fehlender Grundkarte zeigt die Anwendung den Fehler und erhält die Stationsliste.
- [ ] **Große Bestände untersuchbar halten.** Suche nach ID, Filter für Lauf, Rolle, Position unbekannt, Daten veraltet und nie empfangen vorsehen. Bei vielen Markern gruppiert die Karte nach der Ansicht, während die Liste den vollständigen Bestand auffindbar hält. **Abnahme:** Eine erwartete stille Station lässt sich über die Suche zuverlässig finden, auch wenn zahlreiche andere Meldungen eingehen. Gruppen auf der Karte werden nicht mit einer gemessenen Funkabdeckung gleichgesetzt.
- [ ] **Hinweise zunächst mit nachvollziehbaren Regeln erzeugen.** Der erste Umfang umfasst fehlende erwartete Quellen, veraltete Messwerte, unklare Zeitbasis, alte Positionsangaben, widersprüchliche IDs, Erfassungsausfall und ältere Verbindungsbelege. Die Auswertung läuft pro ausgewähltem Lauf und Zeitpunkt. **Abnahme:** Jeder Hinweis enthält betroffene Station oder Datenquelle, auslösenden Beleg, Zeitpunkt, Regel, verwendeten Grenzwert, offene Information und einen geeigneten Prüfschritt.
- [ ] **Prüfschritte passend zum Datenproblem anbieten.** Beispiele sind „Zeitbasis dieser Quelle bestätigen“, „Positionsangabe mit ihrem Ursprung abgleichen“, „zugehörige Empfangsereignisse öffnen“ oder „prüfen, ob die Quelle in diesem Lauf erwartet wird“. **Abnahme:** Ein Nutzer versteht den Grund für den Vorschlag und kann den Beleg öffnen. Ein fehlender Empfang allein erzeugt keine Behauptung über einen defekten Knoten. Ein einzelner alter Pfad erzeugt keine Zusage über aktuelle Erreichbarkeit.
- [ ] **Hinweise bündeln und ihren Verlauf erhalten.** Wiederholte Meldungen derselben Ursache aktualisieren einen bestehenden Hinweis. Öffnen, bestätigen, zurückstellen und auflösen sind verschiedene Aktionen mit protokolliertem Zeitpunkt. **Abnahme:** Bei einer andauernden Pause entstehen keine hunderten identischen Kartenmeldungen. Ein vom Nutzer geschlossener Hinweis und eine durch neue Daten behobene Ursache bleiben unterscheidbar.
- [ ] **Grenzwerte pro Messkanal vereinbaren.** Temperatur, Statusmeldung und periodische Positionsangabe können unterschiedliche sinnvolle Altersgrenzen haben. Die Konfiguration gehört zum Lauf. **Abnahme:** Zwei Kanäle mit unterschiedlichen erwarteten Intervallen erhalten bei gleicher Pause jeweils den vereinbarten Zustand. Im Replay gelten die damaligen Grenzwerte. Fehlende Anforderungen sind als offene Konfiguration sichtbar.
- [ ] **Grenzen der Interpretation im Beispiel prüfen.** Eine geografisch nahe Station kann unbekannten Empfangsstatus haben. Zwei gemeldete einseitige Verbindungen können zu unterschiedlichen Zeiten entstanden sein. **Abnahme:** Die Oberfläche weist die tatsächlichen Belege aus und lässt daraus entstehende Unsicherheit bestehen. Eine geometrische Entfernung wird als Entfernung bezeichnet, und ein historischer Verbindungspfad behält seine Beobachtungszeit.
- [ ] **Nutzen der Hinweise mit fremden Testpersonen bewerten.** Derselbe zivile Diagnoseauftrag wird mit Karte und Liste sowie mit zusätzlichen Hinweisen durchgeführt. Reihenfolge zwischen Personen wechseln und Antwort vor Einsicht in die Lösung festhalten. **Abnahme:** Richtige Zuordnung fehlender Messstellen, falsche Entwarnungen, benötigte Zeit und Verständnis der Belege dokumentieren. Zusätzliche Hinweise gelangen in den Pilotumfang, wenn sie bei der vereinbarten Aufgabe helfen.

**Erster durchgängiger Kartenfall:** Ein erwarteter Messpunkt ohne Koordinate bleibt in der Liste. Eine zweite Station hat eine alte manuelle Position und einen veralteten Wert. Eine dritte liefert aktuelle Daten. Die Oberfläche zeigt den tatsächlichen Kenntnisstand zu allen drei Stationen. Beim Öffnen der zweiten Station führt ein Hinweis zu ihrer ursprünglichen Positionsangabe und zum letzten Messereignis. Eine neue bestätigte Positionsbeobachtung aktualisiert die Karte samt Historie. Dieser Ablauf braucht zunächst nur echte manuelle Eingaben und einen protokollierten Datenlauf.

Die Begriffe „geografische Karte“ und „diagnostische Vorschläge“ bezeichnen hier die Anzeige von Beobachtungen und die Prüfung ihrer Datenqualität. Automatische Koordinaten für das Ausbringen von Stationen sowie Ballonflug-, Ventil- und Abwurfplanung erfordern eine gesonderte Bewertung und gehören nicht zu den beschriebenen Implementierungsaufgaben.

## 1. Repo state to reconcile

`main` is sparse; work is split across branches. Run `git fetch --all --prune` before coding and record exact refs/SHAs. See [`branch-map.md`](branch-map.md).

| Branch (last reviewed) | Keep/use | Guardrail |
|---|---|---|
| `docs/plan` `4c9d36b` | Historical product/architecture draft | Not a source of implementation truth. Many features/numbers are unimplemented or inconsistent. Do not copy operational/EW claims. |
| `hardware/build-plan` `47f5286` | CC1101 wiring/BOM/build notes | Hardware owner owns this. Confirm exact modules/boards/pinout before software relies on it. |
| `liam/hackathon-progress` `6424e50` | Freshness/provenance ideas | Planning document, not implemented app. |
| `jan-mechanics` / `feature/dart-enclosure` | Jan's CAD branches | Mechanical ownership stays with Jan; no edits in the software fusion implementation. |
| `main` `682333d` | Old scaffold | Do not assume current project content lives here. Agree merge base with owners. |
| `fusion-all` | Product/implementation roadmap | Implement in small PRs only after latest branch reconciliation. |

Integration rules:
1. Don't blind-merge all branches. Older hardware notes may not match the current kit. Preserve the current hardware owner's ESP32/CC1101 documents and ask before adopting any stale hardware experiment.
2. Confirm actual ESP32 model, CC1101 module/band, pinout, and packet protocol with hardware owner. The chat inventory is not an audited BOM; don't guess wiring or module configuration.
3. Jan owns CAD. Do not change or regenerate his CAD/STLs in software tasks.
4. Pick the runtime stack only after inspecting latest files/tests; document clean offline start and test commands.

## 2. First software milestone and truth contract

Build an **offline network observability platform for real tabletop CC1101 nodes**. It shows actual received packets, parse status, unique IDs where the real protocol provides them, receive time, source freshness, observed packet/path evidence and readings from actual connected sensors. It starts at **`NO DATA / NOT CONNECTED`**, not a fake data stream.

Recorded real bench logs can be replayed, with original capture time and clear `REPLAY` status. An optional deterministic software failure analysis can exist in a separate page/data namespace; it is never presented as live or as a measured link.

### Status labels

- `LIVE`: actual packets/data currently received by the verified CC1101 adapter.
- `REPLAY`: a recorded, provenance-documented bench capture; preserve original time.
- `ANALYSIS`: optional synthetic software-only fixture, isolated from measured state.
- `NOT CONNECTED`, `UNAVAILABLE`, `ERROR`: truthful adapter or sensor states.
- `FRESH`, `STALE`: based on age of the latest unique valid source observation and a visible timeout.
- `LAST HEARD`: last valid node/relay event received; not proof the source data remain current.

Do not claim `alive`, end-to-end `delivered`, physical `coverage`, `located`, RF `range`, or `resilient` without explicit definitions and test evidence. A link-layer ACK is not application delivery. An unparsed frame is not a delivered message.

## 3. Software architecture

```text
ESP32 + CC1101 adapter ─┐
                        ├─► packet parser/validator ─► dedupe + freshness core ─► timeline/dashboard
Real bench-log replay ──┘                                      │
                                                               └─► observed graph from packet evidence
Actual sensor modules ─────► capability/schema validation ────────────────┘

Optional separate analysis tool: artificial fixture ─► analysis-only graph/state
Wind-layer drift module: modelled track + stated sensitivity band only
```

- **Radio adapter:** real CC1101 driver using hardware-owner-confirmed setup and packet format. Explicit disconnect and parser errors.
- **Domain core:** schema validation, dedupe, freshness and observed-state reduction. No UI or radio-driver dependencies.
- **Live:** only actual adapter events; never inject canned data.
- **Replay:** actual saved bench logs; never relabel as live or change timestamps.
- **Observed graph:** only nodes/links evidenced in actual received/logged packets. Mark unknown states explicitly. Geographic station observations have their own source, time and uncertainty and follow the active map TODO above.
- **Diagnostic suggestions:** deterministic rules produce a reason, supporting event IDs, configuration and a proposed data-verification step. Their lifecycle is recorded per run.
- **Sensors:** profiles/readings only for physical modules that have actually been inventoried and attached. Missing device means `NOT CONNECTED`; never make up readings.
- **Analysis:** optional synthetic tests in a separate store/page; impossible to blend with live/replay state.
- **Wind/drift:** `src/wind.py` consumes a public pressure-level forecast (recorded or live) and returns a modelled ground track and release-time candidates with a stated sensitivity band. It never feeds measured topology/RF state and its output is not a position fix.

## 4. Contracts before UI polish

### 4.1 Captured event

```json
{
  "schemaVersion": 1,
  "captureEventId": "capture-01:evt-000042",
  "wireMessageId": "id-from-real-packet-or-null",
  "nodeId": "verified-node-id-or-unknown",
  "eventType": "telemetry-or-raw-frame",
  "generatedAt": null,
  "receivedAtHostMs": 1700000000250,
  "clock": "host-monotonic",
  "mode": "live",
  "pathEvidence": "direct-or-observed-relay-or-unknown",
  "parseStatus": "parsed-or-error",
  "rawBytesBase64": "...",
  "payload": null
}
```

Schema example only; packet fields must be sourced from actual hardware-owner documentation. Do not create a wire ID that isn't present. If source-generation time is absent, show unknown. Host receive timestamp is not a shared ESP32 clock. Store raw bytes and parse errors so results can be audited. Duplicate messages don't refresh source age.

### 4.2 Sensor contract

Describe only verified modules: device identity/connection, capability names, type, units, schema version, provenance, and timestamp basis. This is not an assumed inventory. Reject unknown versions or invalid values. Never generate placeholder readings.

### 4.3 Run artifact

Each run exports raw packet/parse events, board/module identity as verified, approved bench configuration, host receive times, metric definitions, and notes. Record actual frames vs unique parsed messages vs duplicates vs errors separately. Don't report delivery ratio or latency without the corresponding measurement definition and raw log.

### 4.4 Wind profile contract

The drift module (`src/wind.py`) consumes a public pressure-level wind forecast. Normalise it once into this shape; never pass a raw provider response into the model.

```json
{
  "provenance": {"source": "open-meteo", "endpoint": "...", "model": "icon_eu",
                 "retrievedAt": "2026-11-28T04:22:10Z",
                 "note": "Public forecast model output; not a measurement."},
  "latitude": 52.51, "longitude": 13.41, "elevation": 38.0,
  "levels": [1000, 925, 850, 700, 500],
  "hours": [
    {"time": "2026-11-28T00:00Z", "epoch": 1795824000.0,
     "levels": {"850": {"height_m": 1544.0, "speed_ms": 8.75, "from_deg": 104.0}}}
  ]
}
```

Rules:

- `speed_ms` is metres per second. Providers usually return km/h; convert on ingest (×1000/3600) and reject an unexpected unit instead of guessing.
- `from_deg` is the meteorological *from* direction, clockwise from north. Do not silently switch to a *toward* convention.
- `height_m` is the geopotential height of the pressure level. A level missing speed, direction **or** height is dropped, never filled in.
- `provenance` is mandatory and travels with every result into the UI and the export.
- A recorded profile may be stored under `data/` for offline runs (`data/wind-forecast-sample.json`). Tests and the offline API path use a recorded profile and never touch the network.

### 4.5 Drift-plan contract

The forward track (`simulate`) and the release-time search (`plan_release`) return model output, not a position fix:

```json
{
  "launch": [52.52, 13.41], "target": [52.7, 14.4],
  "arrival_s": 14400.0, "mode": "float", "float_level": 850,
  "assumption": "Sensitivity band uses an assumed wind error of 15% and 10 deg direction offset; it is not a calibrated forecast uncertainty.",
  "candidates": [
    {"start_hour": 0, "start_time": "2026-11-28T00:00Z",
     "end_lat": 52.814, "end_lon": 11.443, "end_height_m": 1544.0,
     "miss_m": 199300.0, "miss_band_m": [179000.0, 219800.0]}
  ]
}
```

Algorithm (fixed, so a second implementer reproduces the same numbers):

1. Convert each level to `(height_m, u, v)` with `u = -speed·sin(from)` and `v = -speed·cos(from)` (east/north, m/s).
2. Build a per-hour vertical column, sort by height, and interpolate linearly between levels. Below the lowest / above the highest level, clamp to the nearest level (documented, never an invented gradient).
3. Interpolate linearly in time between two forecast hours for a requested instant.
4. Integrate the track with a small fixed step (`dt`, default 30 s): `dlat = v·dt/R`, `dlon = u·dt/(R·cos(lat))`, `R = 6 371 000 m`. `mode=float` holds the level's geopotential height; `mode=lift` rises at `rise_m_per_min` to that height, then floats.
5. Inverse search: for every candidate start hour, integrate to `arrival_s` and record the great-circle miss distance to the target; sort ascending.
6. Sensitivity band: re-integrate with the wind speed scaled by `1 ± wind_error` and the *from* direction offset by `± direction_error_deg`, and report the min/max miss. Label it as an **assumed** error spread, never as a calibrated uncertainty.

Hard limits:

- Output is `MODELLED — NOT A MEASUREMENT`. It is never a guaranteed landing point, a delivery confirmation, or a placement guarantee.
- No transmit, valve, release or drop actuation. No covert-communication, low-probability-of-intercept or EW function.
- The only network call is the forecast fetch; the map, capture and the rest of the platform stay offline.

## 5. Dashboard

### A. Live/replay timeline (primary)

- Persistent global mode, adapter health, selected node/source.
- Default page is honest `NO DATA / NOT CONNECTED` until hardware or a real log is selected.
- Show latest unique wire ID if present, receive time, source age/unknown, freshness, timeout, parse errors, duplicates, and separate node/relay `LAST HEARD`.
- Timeline of actual receives, parse errors, duplicate detections, stale transition, observed interruption/recovery, and forwarding evidence only when seen in a packet/log.
- Replay controls read captured data and preserve capture timestamps/provenance.
- Export raw log and metric summary with configuration.

### B. Geographic station view and observed topology

- Display node IDs and links only when supported by actual packet/capture evidence.
- Every edge can show supporting event IDs and observation times. Unknown link state is not drawn as connected.
- Geographic station positions carry source, observation time and available accuracy. Stations with unknown positions remain accessible through the inventory. The active map TODO defines offline use, history and diagnostic suggestions.

### C. Connected sensor view

- List only verified connected modules and actual capability/readings.
- Show units, receive time, provenance, and disconnection/errors.
- No placeholder or generated data.

### D. Analysis and wind-drift planning

- Synthetic failure analysis is a clearly separate mode marked `ANALYSIS — NOT A MEASUREMENT`; it cannot change measured state.
- The wind-drift module runs from a recorded or live public forecast and reports source, model, retrieval time and an assumed-error band. It returns modelled positions and release windows; it does not command a release, valve or flight and makes no covert-communication or EW claim.

## 6. Real CC1101/ESP32 implementation sequence

The CC1101 path is the first radio integration. Hardware owner supplies exact module/board/pinout and packet specification; software does not guess electrical details.

1. **Identify and contract:** record verified board/module/band, wiring reference, packet bytes/fields and any true message-ID/timestamp fields.
2. **Pure parser:** unit tests against documented packet examples and actual captured fixtures, including malformed/short/unknown-version/duplicate cases.
3. **Real receive:** ESP32 receives CC1101 frames; dashboard displays raw/parsed events and parser errors. Save a raw bench log.
4. **Two-node test:** real CC1101 transmit/receive on closed tabletop; record sent inputs and received frame IDs/logs. Distinguish any hardware/link ACK from app acceptance.
5. **Freshness:** pause source, verify `STALE`; duplicate doesn't reset age; new valid actual frame restores `FRESH`; source time remains unknown if not on wire.
6. **Single relay (optional next stage):** only if relay firmware and actual forward evidence are supplied. At sink, distinguish direct from forwarded reception. Test no-relay and relay cases with raw logs.

No simulator may be labelled CC1101. If disconnected, show disconnected. Each stage needs a runnable test, artifacts, and limitations; don't claim it was done without running it. No multi-hop/field functionality implied by a tabletop test.

## 7. Claude implementation milestones

Claude implements one milestone/PR at a time and updates this checklist with evidence.

### F0 — Reconcile repo and owners

- [ ] Fetch latest refs; record SHAs, open PRs, base branch and dirty state.
- [ ] Preserve hardware-owner files and Jan-owned CAD. No blind branch merge.
- [ ] Get actual CC1101/ESP32 config and packet contract from hardware owner.
- [ ] Choose stack from inspected repo state; document offline start/tests.

**Gate:** provenance and owners clear; no guessed hardware facts.

### F1 — Real CC1101 receive and parser

- [ ] Implement parser from actual packet specification and a real driver/adapter.
- [ ] Add test fixtures from captured real packets; retain raw bytes and parse status.
- [ ] Implement no-data/disconnect/error UI state.

**Gate:** actual CC1101 packet is captured on the verified tabletop setup; raw log exists; no canned live data.

### F2 — Freshness and timeline

- [ ] Dedupe using actual wire message ID when available; otherwise report ID unavailable and use capture IDs only for log rows.
- [ ] Implement visible freshness timeout and separate node/relay last-heard.
- [ ] Add timeline and replay of genuine captured logs only.

**Gate:** pause real transmitter, stale is shown; duplicate doesn't refresh; actual new frame restores freshness. Tests cover invalid packet, timeout and disconnect.

### F3 — Observed topology

- [ ] Derive graph only from packet/path evidence; label unknown/inferred edges.
- [ ] Add event/time evidence drilldown per observed edge.
- [ ] Implement the geographic station view with position provenance/history, unknown-position inventory and offline background according to the active map TODO.
- [ ] Implement diagnostic rules with supporting evidence, per-channel thresholds and recorded hint lifecycle.

**Gate:** no edge appears from hypothetical input; tests assert topology derives from live/replay records only.

### F4 — Actual sensor modules

- [ ] Inventory physically available sensors with hardware owner; verify interfaces/units.
- [ ] Implement validated profiles/readings only for those devices.

**Gate:** real connected sensor data can be traced to device/log. If no sensor is in the kit, block this milestone; no placeholder readings.

### F5 — Run artifacts and replay

- [ ] Export raw packet/parse logs, config, timestamps and metric definitions.
- [ ] Replay real logs with `REPLAY` status; preserve original capture time.

**Gate:** replay reproduces timeline/state and never appears `LIVE`.

### F6 — Analysis and wind-drift planning

**Implemented:** `src/wind.py` (profile ingestion, `simulate`, `plan_release`), `src/test_wind.py` (15 offline tests), `data/wind-forecast-sample.json`, and the `GET /api/wind` / `POST /api/flight-plan` endpoints with a recorded-profile path for offline use.

- [ ] Separate synthetic graph/failure analysis from measured data and test storage/API isolation.
- [x] Implement the forecast data contract (4.4) with provenance and unit/level validation.
- [x] Implement the forward track (float and lift) and the release-time search with a sensitivity band (4.5).
- [x] Ship a recorded offline profile and offline tests that reproduce the analytic cases.
- [ ] Wire the drift module into the UI: launch point, target, mode/level, the modelled track on the map, the candidate release times with their band, and a persistent `MODELLED — NOT A MEASUREMENT` badge.
- [ ] Make the offline path first-class in the UI: load a recorded profile from `data/` when the network is unavailable, and show the forecast retrieval time and model instead of failing silently.
- [ ] Keep drift state out of the measured store: a drift run is its own artefact and never mutates stations, links or readings.
- [ ] Compare one modelled track against an actual tracked flight or a documented reference trajectory and record the difference; until then the model's accuracy is unverified.

**Acceptance:** A recorded profile produces the same track in the CLI, the API and the UI. With the network off, the UI falls back to the recorded profile and shows its provenance. The map draws the modelled track and candidate release times, all carrying the model badge. A drift run never changes a measured station or link. The band widens when the assumed wind error is raised and shrinks when it is lowered.

**Gate:** analysis cannot mutate live state; drift output is labelled as a model result and never presented as a measured position or a delivery confirmation. One real trajectory comparison exists before any accuracy is claimed.

### F7 — Packaging and independent review

- [ ] Clean offline install/run/test steps, CI where practical, 2-minute truthful demo.
- [ ] Attach logs and limitations for each claim.
- [ ] Run critical review lenses below; resolve or document findings.

**Gate:** actual tabletop CC1101 path and actual readings/logs demonstrated; no plan-only feature called done.

## 8. Definition of done

A clean offline checkout connects actual CC1101 tabletop nodes, shows packets actually received, observed topology evidence, parse/errors, freshness/disconnect/recovery, and actual sensor data if a sensor is available; saves/replays authentic logs; and runs tests. When hardware isn't attached, it clearly says `NOT CONNECTED`. Optional analysis remains isolated. Any wind-drift output is labelled as a model with a stated sensitivity band and is never presented as a measured position. Every performance claim links to raw evidence and exact setup.

## 9. Critical independent review — no fake field personas

Use rigorous reviews from labeled analytical perspectives, but do **not** roleplay a Ukrainian soldier/veteran or claim field experience:

1. **Systems/reliability:** state separation, IDs, duplicates, stale/disconnect/recovery, failure tests.
2. **RF bench-test:** measured packet logs, parser correctness and limits of actual tabletop evidence only.
3. **Embedded/software:** packet parsing, timestamp semantics, driver/adapter errors, reproducible test.
4. **Safety/compliance:** accidental physical-release/flight/operational features and truthful labels.
5. **Critical product/user:** actual user need, decision supported by dashboard, evidence behind each claim.
6. **Wind-drift/atmospheric:** units and direction convention, interpolation/clamp limits, the integration step and its convergence, offline reproduction from a recorded profile, and that the band is an assumed-error spread rather than a calibrated one. Confirms output is `MODELLED`, not measured, and contains no EW/covert function.

Each review must give file/test references, severity, reproducible finding, acceptance criterion and dissent. No jammer resistance, concealment, low-observability or electronic-attack analysis. Wind-drift tracks are reviewed as model output with an explicit error band, never as a delivery or placement guarantee.

## 10. Claude Code instruction

> Begin with `CLAUDE.md` and `docs/claude-implementation-handoff.md`. Inspect the current code and working tree, preserve existing data and API callers, and implement the documented phases with their acceptance evidence. Start with runs, expected inventory and the persistent station list. Keep missing hardware details visible while continuing independent software work. Use `docs/hardware-software-handoff.md` to obtain the actual firmware output and record real integration separately from software fixtures. Report functionality reachable through the documented application entry point and the verification still pending.

At each milestone report changed paths, exact command/tests/results, hardware actually used, provenance mode, assumptions, limits and failures. Never say “works” without running the test.
