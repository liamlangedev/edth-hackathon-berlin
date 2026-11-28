# Software-Fixtures

Diese Dateien sind **keine Hardware-Mitschnitte**. Sie dienen ausschließlich den Softwaretests und tragen deshalb eine eigene Kennzeichnung.

| Datei | Herkunft | Kennzeichnung |
|---|---|---|
| `cc1101-receiver-documented.txt` | Zeilen 1–2 stammen wörtlich aus [hardware/cc1101_433mhz/README.md bei c8d4a03](https://github.com/janburhoffAI/edth-hackathon-berlin/tree/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz) bzw. der `Serial.println`-Ausgabe des Empfänger-Sketches. Zeilen 3–4 sind die im Sketch vorhandenen Fehlermeldungen in ihrer Druckform. | `DOKUMENTIERT, NICHT AUFGEZEICHNET` |
| `cc1101-base-serial-synthetic.txt` | Synthetischer Datensatz nach den seriellen Ausgabeformaten der Basis-Sketches aus [PR #5](https://github.com/janburhoffAI/edth-hackathon-berlin/pull/5) auf `main`, Commit `9b9979b`. | `SYNTHETISCH — KEIN MITSCHNITT` |

Ein echter Mitschnitt entsteht beim Anschluss automatisch. Die Oberfläche speichert jede USB-Zeile als Rohdaten mit Erfassungssitzung. Der Export eines solchen Laufs ist der Nachweis. Ein Fixture darf nie als Live- oder Replay-Lauf ausgegeben werden.

Testlauf: `node --test src/test_capture.cjs`
