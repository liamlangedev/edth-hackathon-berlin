# Basisstation: Was der neue Hardware-Stand für `fusion-all` ändert

## Befund zu PR #5

[PR #5](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/5) wurde als `9b9979b` in `main` gemergt. Er liegt getrennt vom alten CC1101-Tischversuch `c8d4a03`: Die dokumentierte, feste Drei-Geräte-Kette besteht aus einem NodeMCU/ESP8266 mit Schallmodul, einem ESP32 als Zwischenstation und einem TTGO ESP32 als Basis. Im Code bestätigen die Geräte den jeweiligen Empfangsabschnitt. Das bedeutet: `CONFIRMED` am ersten Board ist noch kein Empfangsbeleg der Basis. Die Hardware-README berichtet 14 Anfragen an der Basis auf dem Tisch; daraus folgt keine Ende-zu-Ende-Quote, Reichweite oder allgemeine Mesh-Funktion. Der angeschlossene Aufbau kann abweichen.

**Übernahme in `fusion-all`:** lokaler USB-Leseadapter, Rohprotokoll, Dashboard und Export. Keine Kopie oder Änderung der Sende-, Funk-, ACK- oder Ausbringungsfirmware. Die bisherige USB-Erfassung für `c8d4a03` funktioniert weiter. Beide Basisvarianten aus PR #5 geben das gleiche serielle Format aus. Die optionale Web-Version ist ein separates HTML-Dashboard der Basis mit kurzer flüchtiger Historie, keine JSON-API; sie verbindet sich als WLAN-Client und erstellt laut Sketch keinen Hotspot.

## Echte Aufnahme prüfen

1. Einen neuen Live-Lauf unter `http://localhost:8765` anlegen. Die Basis per USB verbinden; ein CP2102 ist unter Linux oft `/dev/ttyUSB0`, identifiziert aber nicht die Firmware. Andere serielle Monitore schließen, damit nur ein Programm den Port benutzt. Bei fehlender Berechtigung den lokalen Rechnerverantwortlichen fragen, statt den Port global freizugeben.
2. Im Dashboard unter **USB verbinden** den Basis-Port bei **115200 Baud** wählen. Einige Adapter/Monitore können beim Öffnen einen Reset auslösen. `Base station ready. Listening for requests...` bestätigt nur die Initialisierung; ein tatsächlicher `REQUEST …` ist der Beleg für einen Eingang.
3. Im **Protokoll** die Originalzeile und die geparsten Felder prüfen. Synthetische Beispiele niemals als Live-Mitschnitt importieren. Als Beleg für diesen konkreten Versuch den Lauf exportieren; ohne echte Zeile bleibt der Nutzdateneingang offen.

| Basis-Ausgabe | Interpretation im Laptop |
|---|---|
| `REQUEST from node 2` | Unmittelbare Herkunft laut Basis (`cc1101-base-input:2`), keine Identität eines entfernten Sensors. Keine automatisch erzeugte Pfadkante. |
| `sound #…` | Nachrichtenzähler, kein Zeitstempel. Ohne Boot-ID keine sichere Duplikatzuordnung zwischen Neustarts. |
| `value=…` | Weitergereichte 16-Bit-Uptime aus dem Sender-Sketch. Schall löst das Ereignis aus; der gesendete Wert ist **kein Pegel**, keine dB-Angabe und keine UTC-Zeit. |
| `RSSI`, `LQI`, `total` | Empfangsdiagnostik der Basis; `total` ist ihr lokaler Request-Zähler, nicht die Anzahl erzeugter Ereignisse. |
| `Repeat of #…`, CRC-Fehler | Diagnostische Rohzeilen, kein zweiter Sensordatensatz. |

**WLAN:** Zugangsdaten lokal lassen (nie in Git, Logs oder Screenshots). Wenn die Basis-Webseite gebraucht wird: Die IP aus `Wi-Fi connected. Open this in Chrome: …` nutzen und im selben Netz öffnen. Der Hostname allein garantiert keine Namensauflösung. Für die Laptop-Plattform ist WLAN nicht erforderlich; sie bindet weiterhin nur an Loopback.

## Sleep-Entscheidung für den stationären Aufbau

**Jetzt keine Boardmigration und kein Sleep-Patch.** Vor der Wahl unterscheiden, was ein Gerät leisten soll: Die USB-/Web-Basis soll während der Aufzeichnung verfügbar sein. Eine asynchrone Empfangsstation darf nicht als erreichbar gezählt werden, während ihr Empfänger schläft. Ein Sensor mit zeitgesteuerter Messung kann konzeptionell zwischen Messungen schlafen; ein Schall-Trigger, der im jetzigen Sketch durch laufendes Abfragen des Analogeingangs entsteht, funktioniert im Deep Sleep nicht auf dieselbe Weise. Ein nicht beobachtetes Ereignis ist kein nachgewiesenes Nichteintreten.

| Entscheidung | Empfehlung | Nachweis |
|---|---|---|
| Vorhandene ESP8266-Quelle | Für den dokumentierten Tischaufbau behalten. | Reale Ausgabe aufzeichnen; keine Laufzeit aus dem Chipdatenblatt ableiten. |
| Neuer ziviler Labor-Sensorknoten | Als Erstes eine konkret verfügbare ESP32-Variante auf dem Tisch vergleichen; ESP8266EX ist beim Hersteller NRND. Ein Boardwechsel allein spart noch keine Energie. | Leistungsaufnahme am Batterieeingang einschließlich Regler, LEDs, Funkmodul und Sensor messen. |
| Basis / Empfangsrolle | Im ersten Nachweis über USB betreiben und beim Mitschnitt nicht schlafen lassen. | Nachweisen, dass erwartete Erfassungszeit und Unterbrechungen im Log getrennt bleiben. |
| Separater Vergleich: zeitgesteuerter stationärer Umweltsensor | Aktives Messen und Schlaf als getrennte Zustände vermessen. | Pro Versuch Versorgung und Messintervall festhalten, Tagesenergie integrieren und Schätzung klar von gemessener Laufzeit trennen. |

Quellen: [Espressif: ESP32 Sleep Modes](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/sleep_modes.html), [ESP8266EX-Datenblatt](https://documentation.espressif.com/0a-esp8266ex_datasheet_en.html), [Hardware-Basis und Messbogen](hardware-basis-recherche.md). Die Architektur hier betrifft die stationäre Erfassung, nicht die Auslegung eines eingesetzten Funknetzes.
