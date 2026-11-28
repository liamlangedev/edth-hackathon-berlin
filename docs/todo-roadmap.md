# TODO-Roadmap nach kritischem Repo-Audit

**Stand:** 28.11.2026 · Grundlage: alle Remote-Branches, aktuelle Firmware-Sketches, Plattformcode, bestehende Tests und `docs/kritik-und-luecken.md`.

## Ziel und Umfang dieser Roadmap

Der unmittelbar sinnvolle nächste Schritt ist eine **ehrliche, stationäre Hackathon-Demo** der tatsächlich vorhandenen Funkverbindung und der lokalen Plattform. Die Demo darf Fähigkeiten wie Mesh-Routing, automatische Relais, Ausbringungsplanung, Positionierung oder Störfestigkeit nicht suggerieren, wenn sie nicht implementiert und anhand eines reproduzierbaren Tests belegt sind.

Diese Roadmap ist für einen sicheren Prüfstand mit kontrollierten Geräten und zivilen Daten. Sie enthält **keine** Funktion für militärische Ausbringung, taktische Netzplanung, geheime Kommunikation, Vermeidung gegnerischer Peilung, Störfestigkeit gegen einen Gegner oder automatische physische Freigabe/Abwurfsteuerung. Die bestehende Modellierung von Wind ist nicht als operative Flug- oder Ausbringungssteuerung zu erweitern.

## P0 — Demo-Aussage vor Code

- [ ] **Produktbehauptung festlegen:** Ist der Hackathon-Demonstrator ein gemessener Punkt-zu-Punkt-Funklink, eine lokale Plattform oder ein echtes Mesh? Mit dem aktuellen Hardwarecode ist nur der erste Punkt belegt.
- [ ] **Drei Zustände im Pitch unterscheiden:** `IMPLEMENTIERT UND GETESTET`, `KONZEPT / AUSblick`, `OFFEN / NICHT GEPRÜFT`. Jede Folie und jeder UI-Zustand, der mehr behauptet, wird korrigiert.
- [ ] **Zwei Ballons / ein Stationsaufbau als Hypothese behandeln:** erst Hardwareinventar, zulässiger Vorführort, sichere Befestigung und Veranstalterfreigabe klären. Ein Ballon- oder Freigabeablauf wird nicht durch die Software gesteuert. Ohne Freigabe: Tischdemo mit zwei stationären Funkgeräten.
- [ ] **Keine „1 Station plus 2 Ballons = Mesh“-Aussage:** Eine Station, die zwei Sender empfängt, belegt Mehrquellenempfang, nicht Weiterleitung oder Mesh. Für jede echte Relay-Aussage wäre ein eigener reproduzierbarer Firmwaretest mit Rohprotokoll erforderlich.

## P0 — Tatsächliche Hardware und Schnittstelle

- [ ] Geräteinventar mit Boardmodell, Funkmodul-Aufdruck/Band, Firmware-Commit, Antenne, Sensor, Versorgung und Eigentümer aufnehmen.
- [ ] Aktuellen Textoutput des CC1101-Empfängers mit einem **echten gespeicherten Log** belegen; das vorhandene Fixture bleibt als Beispiel gekennzeichnet.
- [ ] Empfangsstatistik, Senderzähler und tatsächlich gemessene Quellwerte im Datenvertrag auseinanderhalten. Sender-`value` ist im bestehenden Sketch Laufzeit, keine Sensormessung.
- [ ] Die Eingangsvoraussetzungen von Plattform und Firmware beschreiben. Dokumentierte Textzeilen sind parsbar; ein durchgängiger Lauf mit echter Hardware ist noch nicht nachgewiesen.
- [ ] Jede im Pitch genannte Funktion auf eine Quellcodedatei, ein reproduzierbares Testprotokoll und einen verantwortlichen Owner zurückführen.

## P0 — Sensor: Mikrofon, kein Flame-Feature erfinden

- [ ] Vorhandenes Sensormodul anhand Aufdruck und Verdrahtung identifizieren. Das „Big Sound“-Label allein sagt nicht, welche physikalische Messgröße ausgegeben wird.
- [ ] Falls tatsächlich ein Mikrofonmodul vorhanden ist: zuerst entscheiden, ob die Demo einen Roh-ADC-Wert, einen herstellerseitigen Pegel oder nur einen Schwellwert zeigen soll. Ohne kalibriertes Messverfahren keine dB-A/dB-SPL-Angabe.
- [ ] Ein Flammenmodul nicht in Hardwareliste, UI-Beispieldaten oder Pitch als Produktanforderung darstellen, wenn das Team nur ein Mikrofon verwenden will. Den Platzhalter im Sensorprofil entfernen oder explizit als unbestätigt markieren.
- [ ] Für eine Mikrofon-Demo harmlose, reproduzierbare Stimuli, Messabstand, Hintergrundgeräusch und Grenzen dokumentieren. Aus „Ton erkannt“ keine Drohnen-/Personenidentifikation ableiten.
- [ ] „5-inch“-Drohnen-Erkennung bleibt **nicht implementiert und nicht nachgewiesen**. Der vorhandene schmalbandige CC1101-Link ist kein breitbandiger Funkdetektor; ein Mikrofon-Rohwert allein ist keine Klassifikation.

## P0 — Antennen, Reichweite und Funkrechtsprüfung

- [ ] Tatsächliche Funkband-Abstimmung des Moduls am Aufdruck/Datenblatt feststellen. Die CPU kann den CC1101-Chip abstimmen, aber das Anpassnetzwerk der konkreten Modulplatine muss zum Band passen.
- [ ] Tatsächlichen Antennentyp, Anschluss, Einbau und Polarisation für den Prüfstand dokumentieren. Keine Antennen- oder Reichweitenangabe aus einem anderen Branch als Messwert übernehmen.
- [ ] Reichweite am **genehmigten, kontrollierten Testort** messen: Abstände und Gerätehöhe, Paketanzahl, empfangene Pakete, RSSI/LQI, Ausrichtung und Umgebungsbedingungen protokollieren. Keine Extrapolation aus einer Freiraumformel als garantierte Reichweite verkaufen.
- [ ] Frequenznutzung, Sendeleistung und Duty-Cycle vor jedem Funkversuch anhand der für das konkrete Gerät/Band geltenden aktuellen Vorgaben und Veranstalterregeln prüfen lassen. Bei Unsicherheit nur abgeschirmt/kabelgebunden oder gar nicht senden.
- [ ] Kein Konzept, Test oder UI für Ausweichen vor Peilung, Verschleierung des Senders, gegnerische Triangulation oder Störung entwickeln.

## P0 — Batterie und Laufzeit

- [ ] Pro realem Gerät Akku-/Versorgungsmodell, Nennkapazität, DC/DC-Verluste, Funkzustand und Sensorlast aufnehmen.
- [ ] Strom im tatsächlichen Send-/Empfangs-/Idle-Profil messen; Mittelwert, Spitzenstrom, Versorgungsspannung und Messgerät nennen.
- [ ] Laufzeit nur als **Messung** berichten, wenn ein realer Lauf von Start bis Abschaltung protokolliert wurde. Jede Hochrechnung separat als Schätzung mit Annahmen markieren.
- [ ] In der Plattform zunächst Felder zur Aufnahme von Versorgung, Start, Ende, Unterbrechung und Messmethode ergänzen; keine scheinpräzise Laufzeit vorgeben.
- [ ] Für den Demonstrator Akkus sicher laden/transportieren und eine verantwortliche Person bestimmen.

## P1 — Plattform: Operator-Pipeline statt gleichrangiger Tabs

- [x] Hauptnavigation auf vier Arbeitsstationen ordnen: **Vorbereiten → Aufnehmen → Auswerten → Übergeben**. Technische Ansichten bleiben über eine sekundäre Auswahl erreichbar.
- [x] Übergangslinks und Statusbeschreibung je Arbeitsstation zeigen, was der Operator als Nächstes tun soll.
- [x] Tisch-Demoplaner für Inventar, Verantwortliche, sichere Checkliste, Belegpfad und Messprotokoll ergänzen.
- [x] Messquote und empfangene Nutzdatenrate aus den eingegebenen Testzählern berechnen; ungültige Zählerkombinationen ablehnen.
- [x] Aktuelle Firmware-Konfiguration (6 B/s Nutzlast-Maximum im gezeigten 1-Hz-Sketch) von gemessener Quote/Nettorate und von Antennen-/Reichweiteneffekten unterscheiden.
- [x] Vorhandenen Windprofilkontext in „Vorbereiten“ zeigen, samt Herkunft, Zeitfenster und Höhenflächen. Das bleibt Wettermodell-Ausgabe, keine Messung oder Funkabdeckung.

## P1 — Plattform: vom Dashboard zum Prüfstand, nicht zum Operationsplaner

- [ ] Eine Ansicht „Demo / Prüfplan“ für den **Tischversuch** spezifizieren: Testschritte, verantwortliche Person, erwartete Eingabe, beobachtetes Ergebnis und Belegdatei.
- [ ] Hardwarestatus pro Quelle unterscheiden: `nicht angeschlossen`, `Beispielfixture`, `Replay`, `echte Aufnahme`. Nie Beispieldaten als Live-Daten erscheinen lassen.
- [ ] Pro Lauf Geräte-/Antenne-/Versorgungs-Metadaten und Messbedingungen versioniert erfassen.
- [ ] RSSI/LQI als Empfangsindikatoren und keine direkte Entfernung/Abdeckung darstellen. Nur gemessene Linkpunkte mit Datum und Setup plotten.
- [ ] Eine Crew-Checkliste nur für sichere, stationäre Demo-Vorbereitung, Rollen, Kabel, Sichtprüfung und Datensicherung erwägen. Keine automatische Platzierung, taktische Stationswahl, Abwurf-/Ausbringungsplanung oder Wegpunkt-/Befehlsfunktion.
- [ ] Die existierende Winddrift-UI mit einem Hinweis versehen, dass sie ein Wettermodell illustriert und nicht den zulässigen oder sicheren Betrieb eines Ballons bestätigt.

## P1 — Mesh als eigenständige, nicht erfüllte Arbeit

- [ ] Teamentscheidung treffen, ob Mesh für den Hackathon tatsächlich ein Lieferziel bleibt oder eine spätere Forschungsfrage ist.
- [ ] Falls es als zukünftiges Ziel bestehen bleibt: neue, von Hardware- und Softwareverantwortlichen gemeinsam verfasste Spezifikation mit begrenztem, gesetzeskonformem Prüfstandsumfang und unabhängigem Sicherheitsreview verlangen.
- [ ] Keine Status-/UI-Kennzeichnung `mesh`, `relay`, `multi-hop`, `self-healing` hinzufügen, bevor ein echter Mehrknoten-Test den jeweiligen Anspruch einzeln belegt.

## P2 — Dokumente und Branch-Hygiene

- [ ] `docs/plan` und Hardwarebranches als getrennte historische Entwürfe kennzeichnen; keine aus ihnen stammende Zahl ungeprüft in den Produktpitch übernehmen.
- [ ] In den Dokumenten Verweise auf nicht vorhandene Dateien (`src/firmware/`, `src/dashboard/`, `src/sim/coverage.py`) korrigieren oder klar als geplante Dateien markieren.
- [ ] Werbeaussagen zu Reichweite, Jammer, Ortung, Geschwindigkeit, Dienstverfügbarkeit oder Akkulaufzeit nur nach unabhängiger Prüfung und sauberem Messprotokoll freigeben.
- [ ] `docs/nachweisstand.md` nach jeder Änderung mit genauem Commit, ausgeführten Tests und offenen Hardware-/Nutzertests aktualisieren.

## Nächster sicherer Demo-Schnitt

1. Nur den vorhandenen Sender und Empfänger an einem kontrollierten Tischaufbau verbinden.
2. Zwei Sender/Quellen im Sollbestand der Plattform anlegen; klar als zwei unabhängige Quellen führen.
3. Echte Empfangszeilen aufnehmen; Rohprotokoll und UI-Zustand nebeneinander zeigen.
4. Eine Quelle pausieren lassen und verifizieren, dass die Plattform „keine neuen Daten“ anzeigt, ohne aus Stille einen Gerätedefekt abzuleiten.
5. Eine sichere Audioquelle nur dann ergänzen, wenn das tatsächliche Mikrofonmodul identifiziert ist; Rohwert/Schwellwert ohne Klassifikationsversprechen zeigen.
6. Versorgung und Funkbedingungen dokumentieren; Reichweite und Laufzeit nur mit Messprotokoll nennen.
7. Präsentation mit „Punkt-zu-Punkt demonstriert; Mesh nicht implementiert“ abschließen.

## Abnahmekriterium

Eine außenstehende Person kann in zwei Minuten unterscheiden, was wirklich am Tisch lief, was nur im Code/Dokument vorhanden ist, welche Messungen reproduzierbar sind und welche Produktfragen offenbleiben. Der Demonstrator erzeugt keine falsche Anzeige für Mesh, Live-Sensorik, Reichweite, Batterie, Erkennung oder Flugfähigkeit.
