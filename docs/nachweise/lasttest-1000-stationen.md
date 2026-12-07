# Lasttest 2026-11-28 06:28:27

**SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis**

- Gerät: Windows-11-10.0.26200-SP0, Intel64 Family 6 Model 165 Stepping 5, GenuineIntel, 12 CPUs, Python 3.12.5
- Parameter: 1000 Stationen, Zielrate 150/s, 60 s, 8 parallele Sender, 9000 Ereignisse
- Erreicht: 117.3/s in 76.73 s; gespeichert 9000, fehlende IDs 0, Fehler 0
- Annahmelatenz: p50 9.3 ms, p95 200.9 ms, max 3979.2 ms
- Zusammenfassung über alle Ereignisse: 0.925 s, Python-Spitze 13.4 MiB, erfüllt 1000/1000
- Journalseite (100): 0.005 s
- Export: 4.5 MiB in 1.55 s (Python-Spitze 17.6 MiB)
- Import desselben Exports: 9000 Ereignisse in 2.07 s (Python-Spitze 31.9 MiB)
- Datenbankgröße: 10.9 MiB

```json
{
 "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
 "date": "2026-11-28 06:28:27",
 "device": {
  "platform": "Windows-11-10.0.26200-SP0",
  "processor": "Intel64 Family 6 Model 165 Stepping 5, GenuineIntel",
  "python": "3.12.5",
  "cpus": 12
 },
 "parameters": {
  "stations": 1000,
  "targetRate": 150.0,
  "durationS": 60.0,
  "workers": 8,
  "events": 9000
 },
 "capture": {
  "seconds": 76.73,
  "achievedRate": 117.3,
  "stored": 9000,
  "missingIds": 0,
  "missingSample": [],
  "errors": 0,
  "errorSample": [],
  "latencyMs": {
   "p50": 9.3,
   "p95": 200.9,
   "max": 3979.2,
   "mean": 57.5
  }
 },
 "summary": {
  "seconds": 0.925,
  "pythonPeakMiB": 13.4,
  "met": 1000,
  "denominator": 1000
 },
 "journalPageSeconds": 0.005,
 "export": {
  "bytes": 4691188,
  "seconds": 1.55,
  "pythonPeakMiB": 17.6
 },
 "import": {
  "events": 9000,
  "seconds": 2.07,
  "pythonPeakMiB": 31.9
 },
 "databaseBytes": 11481088,
 "prefill": null
}
```
