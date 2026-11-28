# Software-Fixtures

Diese Dateien sind **keine Hardware-Mitschnitte**. Sie dienen ausschließlich den Softwaretests und tragen deshalb eine eigene Kennzeichnung.

| Datei | Herkunft | Kennzeichnung |
|---|---|---|
| `cc1101-receiver-documented.txt` | Zeilen 1–2 stammen wörtlich aus [hardware/cc1101_433mhz/README.md bei c8d4a03](https://github.com/janburhoffAI/edth-hackathon-berlin/tree/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz) bzw. der `Serial.println`-Ausgabe des Empfänger-Sketches. Zeilen 3–4 sind die im Sketch vorhandenen Fehlermeldungen in ihrer Druckform. | `DOKUMENTIERT, NICHT AUFGEZEICHNET` |

Ein echter Mitschnitt entsteht beim Anschluss automatisch. Die Oberfläche speichert jede USB-Zeile als Rohdaten mit Erfassungssitzung. Der Export eines solchen Laufs ist der Nachweis. Ein Fixture darf nie als Live- oder Replay-Lauf ausgegeben werden.

Testlauf: `node --test src/test_capture.cjs`
