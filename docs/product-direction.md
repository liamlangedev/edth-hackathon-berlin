# Aktuelle Produktidee und offene Entscheidungen

> **Nachtrag 7. Dezember 2026:** `main` ist inzwischen der Zusammenschluss aus `fusion-all2`, `feature/dashboard-ui`, `pitch/deck` und `feature/433mhz-sound-ack`. Die Einordnung von `main` unten beschreibt den Stand vom 28. November 2026 und bleibt als Verlauf stehen.

Stand 28. November 2026. Grundlage ist die Klarstellung des Projektbeteiligten in der Repo-Review-Unterhaltung. Die technische Machbarkeit und die Annahmen zum Bedarf sind offen. Die Mentorenbewertung steht aus.

## Ziel

Ein großes, kostengünstiges lokales Mesh innerhalb eines Tages bereitstellen und über eine gemeinsame Plattform verstehen und betreiben können. Einfache Hardware soll die Bereitstellung vieler Stationen ermöglichen. Relay-, Kommunikations- und Sensorstationen sowie echte Sensordaten gehören zur Produktidee.

Der vorgeschlagene Ausbringungsmechanismus vom Ballon gehört zum Konzept. Seine Besonderheit, Funktionsfähigkeit und sein praktischer Nutzen müssen noch dokumentiert und unabhängig bewertet werden. Die Bezeichnung „innovativ“ beschreibt bisher die Einschätzung des Teams.

Die Plattform verbindet Stationsübersicht, beobachtete Netzwerktopologie, reale Nachrichten und Sensorwerte, Positionsinformationen mit Unsicherheit sowie dokumentierte Umwelt- und Winddaten. Ihre Planungsansicht soll Annahmen, Bestand, Aufgaben und Nachweise nachvollziehbar machen. Die **Winddrift** gehört als eigenes Modul (`src/wind.py`) zur Plattform: aus öffentlichen Höhenwinddaten entsteht eine modellierte Flugspur und eine Auswahl möglicher Release-Zeitpunkte mit ausgewiesener Empfindlichkeitsbreite. Das Ergebnis ist Modellausgabe, keine garantierte Landeposition. Eine technische Ausbringungs-, Ventil- oder Abwurfsteuerung ist nicht Teil dieses Produktbriefs.

## Problemhypothese und Nutzen

Wo Kommunikationsinfrastruktur fehlt oder ausfällt, kann der Aufbau eines lokalen Netzes erheblichen Zeit-, Material- und Personalaufwand verursachen. Das Team möchte prüfen, ob einfache, günstige Stationen und eine gemeinsame Ausbringungs- und Betriebsidee diesen Aufwand reduzieren können.

Ein Nutzer soll nachvollziehen können, welche Stationen vorbereitet oder als ausgebracht dokumentiert sind, welche tatsächlich empfangen werden, welche Verbindungen beobachtet wurden und welche aktuellen Informationen ankommen. Der erste konkrete Kommunikationsvorgang und die primäre Nutzergruppe sind noch festzulegen.

Die Plattform braucht einen durchgängigen Zusammenhang zwischen Station, Herkunft ihrer Daten, beobachteten Verbindungen und Betriebszustand. Freshness, Parser und Logs unterstützen diesen Zusammenhang. Die reine Anzeige des Datenalters beschreibt nur einen Teil des Produkts.

## Einordnung der bisherigen Dokumente

- `main` bei `682333d` enthält den alten Gerüststand. Die dortigen Platzhalter bilden die aktuelle Produktidee unzureichend ab.
- Die bisherigen Annahmen zu einer Verbindung bei 160 km/h sind laut aktueller Nutzerklärung zu unsicher und werden als historisch behandelt.
- `docs/plan` enthält ältere Architektur- und Leistungsversprechen. Für ihre Übernahme fehlen geprüfte Anforderungen und Nachweise.
- Der frühere Fusion-Plan reduzierte das Produkt auf eine Labor-Testkonsole. Seine Schritte für echte Pakete, Datenherkunft und Replay bleiben als erste Software-Etappe brauchbar.
- `integration/all` bei `64ab306` enthält zusammengeführte Teamarbeit und die Festlegung auf CC1101. Die Zusammenführung bestätigt weder sämtliche alten Aussagen noch eine gemeinsame Produktentscheidung.
- Dieser Produktbrief beschreibt die aktuelle Richtung. Der [Implementierungsplan](claude-fusion-plan.md) beschreibt die erste Etappe. Das [frühere Labordesign](2025-11-28-offline-lab-testbed-design.md) bleibt als historischer Entwurf erhalten.

## Was „groß“, „günstig“, „ein Tag“ und „gut“ bedeuten soll

Vor Zahlen im Pitch braucht jede Eigenschaft eine Definition. Offene Zielwerte bleiben ausdrücklich offen.

| Eigenschaft | Zu klärende Frage | Erforderlicher Nachweis |
|---|---|---|
| Groß | Wie viele Stationen und gleichzeitig aktive Nutzer oder Datenquellen sind für den ersten Anwendungsfall relevant? | Vereinbarter Zielwert und später ein Versuch mit dokumentierter tatsächlicher Teilnehmerzahl |
| Günstig | Welcher Gesamtpreis je nutzbarer Station ist akzeptabel? | Stückliste einschließlich Energieversorgung, Gehäuse, Montage, Ausschuss und anteiligem Bereitstellungsaufwand |
| Innerhalb eines Tages | Wann startet die Uhr, wann endet sie, und wie viel Vorbereitung liegt davor? | Zeitprotokoll mit Personalaufwand, Vorbereitung und einem definierten Nutzbarkeitstest |
| Kommunikation | Welche Nachricht muss zwischen welchen Endpunkten ankommen? | Reale Sende- und Empfangsprotokolle mit einer definierten Annahme durch die Zielanwendung |
| Gut genug | Welche Verzögerung, Datenlücke und Betriebsdauer sind für diesen Vorgang akzeptabel? | Nutzeranforderungen und dazu passende Messungen |
| Einfache Hardware | Welche Teile und Arbeitsschritte braucht jede Stationsrolle? | Verifizierter Aufbau und dokumentierter Aufwand für mehrere Exemplare |
| Sensorfähigkeit | Welcher tatsächlich vorhandene Sensor liefert eine nützliche Information? | Reale Messwerte mit Gerätezuordnung, Einheit und Zeitbasis |

## Fragen für die Mentoren

- [ ] Einen konkreten Vorfall schildern lassen, bei dem lokale Kommunikation fehlte. Welche Information wurde zwischen welchen Menschen oder Geräten gebraucht?
- [ ] Prüfen, ob Bereitstellungszeit und Personalaufwand in diesem Fall wesentliche Engpässe waren.
- [ ] Erfragen, wie die Betroffenen das heute lösen und woran diese Lösung im beschriebenen Fall scheiterte.
- [ ] Einen ersten Kommunikationsvorgang auswählen und seine Mindestanforderungen festhalten.
- [ ] Klären, welche Größenordnung und Gesamtkosten einen praktischen Unterschied machen würden.
- [ ] Erfragen, ob grobe Stationspositionen für den gewählten Vorgang genügen und welche Entscheidung davon abhängt.
- [ ] Das Prinzip des vorgeschlagenen Mechanismus erläutern und nach den stärksten Einwänden gegen den praktischen Nutzen fragen.
- [ ] Vereinbaren, welcher beobachtbare Versuch den Nutzen überzeugend zeigen würde und welches Ergebnis gegen die Idee sprechen würde.

Gesprächsergebnisse mit Datum, Rolle der befragten Person, konkretem Anwendungsfall, Einwand und daraus folgender Entscheidung festhalten. Widersprechende Einschätzungen erhalten einen eigenen Eintrag.

## Konkrete nächste Aufgaben

### Vor dem Mentorengespräch

- [ ] In einem Satz festhalten, was am vorhandenen Mechanismus neu sein soll. Vorhandene CAD-Artefakte und ihre tatsächlichen Prüfungen verlinken.
- [ ] Eine primäre Nutzergruppe und einen ersten Kommunikationsvorgang als Hypothese auswählen.
- [ ] Die vorhandenen ESP32-/CC1101-Module, Energiequellen und Sensoren inventarisieren. Vorhandene Teile und geplante Beschaffung kenntlich machen.
- [ ] Für die Begriffe in der obigen Tabelle offene Zielwerte sammeln. Jede Schätzung erhält ihre Grundlage.
- [ ] Für diese Aufgaben verantwortliche Personen und den nächsten gemeinsamen Abgleich eintragen.

### Plattform und Datenverständnis

- [ ] Für jede Station eine nachvollziehbare Identität und Rolle beschreiben. Dokumentierte Vorbereitung/Ausbringung und beobachteten Empfang mit eigener Quelle und Zeit erfassen.
- [ ] Festlegen, welche tatsächlichen Paketinformationen eine Topologiekante belegen können. Unbekannte Verbindungen bleiben unbekannt.
- [ ] Geografische Position und Netzwerktopologie als unterschiedliche Informationen erklären. Jede Positionsangabe erhält Herkunft, Zeitpunkt und Unsicherheit.
- [ ] Prüfen, was eine grobe Positionsschätzung für den ausgewählten Nutzer tatsächlich leistet. Ein Modellresultat allein bestätigt keine Endposition.
- [ ] Für Wind- und Umweltdaten Quelle, Beobachtungszeit, örtlichen Bezug und Unsicherheit dokumentieren. Die Winddrift ist in `src/wind.py` umgesetzt; die Herkunft je Profil (Anbieter, Modell, Abrufzeit) wird mitgeführt.
- [ ] Reale Sensorwerte einschließlich Einheit, Quelle, Mess- und Empfangszeit anzeigen, soweit diese Angaben verfügbar sind.
- [ ] Quelle pausieren, Relais weiter melden lassen und anschließend einen verspäteten alten Datensatz empfangen. Prüfen, ob die Anzeige den tatsächlichen Informationsstand verständlich wiedergibt.
- [ ] Bei fehlender Entstehungszeit „Alter der Quelldaten unbekannt“ darstellen. Neu empfangen und neu erzeugt haben unterschiedliche Bedeutungen.
- [ ] Einen echten aufgezeichneten Lauf mit Konfiguration und Rohdaten wiedergeben können.

### Tragfähigkeit des Gesamtprodukts

- [ ] Aufwand und Kosten für eine vollständig nutzbare Station erheben.
- [ ] Zeit pro Vorbereitungsvorgang und Fehler beim wiederholten Aufbau dokumentieren.
- [ ] Anforderungen an Betriebsdauer, Wartung und Wiederauffinden mit den Nutzern klären.
- [ ] Verstehen, welche Teile des Nutzens von Kommunikation, Sensordaten, Mechanismus und Plattform jeweils abhängen.
- [ ] Die Zielgröße „innerhalb eines Tages“ nach dem Mentorengespräch mit einem klaren Beginn, Ende und Nutzbarkeitstest definieren.

## Nachweisstand und Entscheidungen

Laut jüngster Rückmeldung des Teams läuft die CC1101-Verbindung bereits. Die konkrete Firmware und ihr Ausgabeformat liegen dem Softwareteil noch nicht vor. Im lokalen Arbeitsstand wurde eine [Laptop-Plattform](local-platform.md) mit USB-Zeilenannahme, HTTP-API, SQLite, Sensor-/Stationsansicht, gemeldeter Topologie, Replay und Aufgaben-/Entscheidungsverwaltung ergänzt. Ein durchgängiger Hardware-/Softwarelauf und ein großes innerhalb eines Tages nutzbares Netz sind im geprüften Branch nicht belegt. CAD-Dateien und Simulationen in anderen Branches benötigen ihre eigene Validierung.

| Entscheidung | Aktueller Stand | Nächster Nachweis |
|---|---|---|
| Funk für den ersten Prototyp | ESP32/CC1101 als gewählte Richtung | Verifiziertes Inventar und echter Empfang |
| Primärer Nutzer und Kommunikationsvorgang | Offen | Mentorengespräch mit konkretem Fall |
| Zielgröße, Kosten und Tagesziel | Zielvorstellung, Werte offen | Anforderungen und Aufwandserhebung |
| Nutzen des Mechanismus | Teamhypothese | Präzise Beschreibung und unabhängige Bewertung |
| Nutzen grober Positionen | Offen | Entscheidung des Nutzers benennen, die davon abhängt |
| Sensoren | Echte Daten gewünscht, Bestand zu prüfen | Identifiziertes Gerät und protokollierte Messung |
| Plattform | Lokaler Prototyp implementiert, API-Regressionstests bestanden | Browserprüfung und durchgängiger Lauf mit realen Hardwaredaten |

Nach dem Mentorengespräch diese Tabelle aktualisieren. Jede übernommene Aussage bekommt ihre Herkunft und ihren Nachweisstand.
