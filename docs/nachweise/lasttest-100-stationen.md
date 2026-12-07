# Lasttest 2026-11-28 06:29:29

**SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis**

- Gerät: Windows-11-10.0.26200-SP0, Intel64 Family 6 Model 165 Stepping 5, GenuineIntel, 12 CPUs, Python 3.12.5
- Parameter: 100 Stationen, Zielrate 50/s, 60 s, 4 parallele Sender, 3000 Ereignisse
- Erreicht: 50.0/s in 60.01 s; gespeichert 3000, fehlende IDs 0, Fehler 0
- Annahmelatenz: p50 10.3 ms, p95 36.9 ms, max 88.3 ms
- Zusammenfassung über alle Ereignisse: 0.178 s, Python-Spitze 1.4 MiB, erfüllt 100/100
- Journalseite (100): 0.005 s
- Export: 1.4 MiB in 0.54 s (Python-Spitze 4.1 MiB)
- Import desselben Exports: 3000 Ereignisse in 0.67 s (Python-Spitze 9.0 MiB)
- Datenbankgröße: 3.6 MiB

```json
{
 "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
 "date": "2026-11-28 06:29:29",
 "device": {
  "platform": "Windows-11-10.0.26200-SP0",
  "processor": "Intel64 Family 6 Model 165 Stepping 5, GenuineIntel",
  "python": "3.12.5",
  "cpus": 12
 },
 "parameters": {
  "stations": 100,
  "targetRate": 50.0,
  "durationS": 60.0,
  "workers": 4,
  "events": 3000
 },
 "capture": {
  "seconds": 60.01,
  "achievedRate": 50.0,
  "stored": 3000,
  "missingIds": 0,
  "missingSample": [],
  "errors": 0,
  "errorSample": [],
  "latencyMs": {
   "p50": 10.3,
   "p95": 36.9,
   "max": 88.3,
   "mean": 16.2
  }
 },
 "summary": {
  "seconds": 0.178,
  "pythonPeakMiB": 1.4,
  "met": 100,
  "denominator": 100
 },
 "journalPageSeconds": 0.005,
 "export": {
  "bytes": 1518141,
  "seconds": 0.54,
  "pythonPeakMiB": 4.1
 },
 "import": {
  "events": 3000,
  "seconds": 0.67,
  "pythonPeakMiB": 9.0
 },
 "databaseBytes": 3788800,
 "prefill": null
}
```
