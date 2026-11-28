# Lasttest 2026-11-28 06:32:39

**SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis**

- Gerät: Windows-11-10.0.26200-SP0, Intel64 Family 6 Model 165 Stepping 5, GenuineIntel, 12 CPUs, Python 3.12.5
- Parameter: 100 Stationen, Zielrate 50/s, 30 s, 4 parallele Sender, 1500 Ereignisse
- Erreicht: 50.0/s in 29.99 s; gespeichert 145500, fehlende IDs 0, Fehler 0
- Annahmelatenz: p50 9.2 ms, p95 40.5 ms, max 90.3 ms
- Zusammenfassung über alle Ereignisse: 0.159 s, Python-Spitze 1.7 MiB, erfüllt 100/100
- Journalseite (100): 0.013 s
- Export: 69.7 MiB in 22.48 s (Python-Spitze 156.8 MiB)
- Import desselben Exports: 145500 Ereignisse in 34.41 s (Python-Spitze 364.0 MiB)
- Datenbankgröße: 182.5 MiB
- Vorbefüllung 144000 Ereignisse direkt in SQLite; Zusammenfassung erster/zweiter/dritter Abruf: 1.818 s / 0.045 s / 0.046 s

```json
{
 "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
 "date": "2026-11-28 06:32:39",
 "device": {
  "platform": "Windows-11-10.0.26200-SP0",
  "processor": "Intel64 Family 6 Model 165 Stepping 5, GenuineIntel",
  "python": "3.12.5",
  "cpus": 12
 },
 "parameters": {
  "stations": 100,
  "targetRate": 50.0,
  "durationS": 30.0,
  "workers": 4,
  "events": 1500
 },
 "capture": {
  "seconds": 29.99,
  "achievedRate": 50.0,
  "stored": 145500,
  "missingIds": 0,
  "missingSample": [],
  "errors": 0,
  "errorSample": [],
  "latencyMs": {
   "p50": 9.2,
   "p95": 40.5,
   "max": 90.3,
   "mean": 15.9
  }
 },
 "summary": {
  "seconds": 0.159,
  "pythonPeakMiB": 1.7,
  "met": 100,
  "denominator": 100
 },
 "journalPageSeconds": 0.013,
 "export": {
  "bytes": 73035621,
  "seconds": 22.48,
  "pythonPeakMiB": 156.8
 },
 "import": {
  "events": 145500,
  "seconds": 34.41,
  "pythonPeakMiB": 364.0
 },
 "databaseBytes": 191315968,
 "prefill": {
  "events": 144000,
  "summarySeconds": [
   1.818,
   0.045,
   0.046
  ]
 }
}
```
