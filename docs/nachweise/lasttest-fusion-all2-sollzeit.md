# Lasttest mit Sollzeit, Startverzug und Fristquote

**SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis**

Erzeugt mit `python3 src/loadtest.py --matrix --duration 60 --workers 4 --repeat 3 --burst-compare` (Abschnitt 2 des [Arbeitsplans](../fusion-all2-plan.md)). Jede angebotene ID hat eine geplante Sollzeit auf einer monotonen Uhr und einen Endzustand; die Fristquote teilt die rechtzeitig bestätigten IDs durch **alle angebotenen IDs**.

- Commit: `27de2488c9ee`
- Gerät: Linux-7.0.0-43-generic-x86_64-with-glibc2.39, x86_64, 8 CPUs, Python 3.12.3
- Profile: 100 Stationen, 50/s, 100 Stationen, 150/s, 1000 Stationen, 50/s, 1000 Stationen, 150/s; je 3 Wiederholungen, 60 s Messfenster, 4 Worker, Frist 250 ms, Nachlauf 2 s, Datenbank je Lauf neu angelegt
- Gemessen werden Startverzug, HTTP-Bestätigung und Sollzeit bis Bestätigung mit `time.perf_counter_ns()`. `storedAt` des Dienstes wird vor der Schreibtransaktion gesetzt und **nicht** als Bestätigungszeit verwendet.

## Ergebnis je Lauf

| Profil | Wdh. | Muster | angeboten | gestartet | bestätigt | gespeichert | fehlend | Fristquote | Start p95 (ms) | max. Rückstand (ms) | ACK p95 (ms) | Sollzeit p95 (ms) | Sollzeit max (ms) | Urteil |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 100 Stationen, 50/s | 1 | even | 3000 | 3000 | 3000 | 3000 | 0 | 100.0 % | 0.2 | 63.4 | 9.8 | 9.9 | 149.4 | erfüllt |
| 100 Stationen, 50/s | 2 | even | 3000 | 3000 | 3000 | 3000 | 0 | 100.0 % | 0.2 | 55.7 | 9.7 | 9.8 | 112.0 | erfüllt |
| 100 Stationen, 50/s | 3 | even | 3000 | 3000 | 3000 | 3000 | 0 | 100.0 % | 0.2 | 67.4 | 9.6 | 9.7 | 110.2 | erfüllt |
| 100 Stationen, 150/s | 1 | even | 9000 | 9000 | 9000 | 9000 | 0 | 99.98 % | 0.3 | 180.1 | 11.2 | 11.5 | 387.0 | Messpunkt (keine Zusage) |
| 100 Stationen, 150/s | 2 | even | 9000 | 9000 | 9000 | 9000 | 0 | 99.98 % | 0.3 | 187.1 | 10.2 | 10.5 | 523.4 | Messpunkt (keine Zusage) |
| 100 Stationen, 150/s | 3 | even | 9000 | 9000 | 9000 | 9000 | 0 | 99.98 % | 0.3 | 222.4 | 9.1 | 9.3 | 549.2 | Messpunkt (keine Zusage) |
| 1000 Stationen, 50/s | 1 | even | 3000 | 3000 | 3000 | 3000 | 0 | 100.0 % | 0.2 | 55.6 | 9.1 | 9.3 | 119.9 | erfüllt |
| 1000 Stationen, 50/s | 2 | even | 3000 | 3000 | 3000 | 3000 | 0 | 100.0 % | 0.2 | 52.1 | 9.8 | 9.9 | 89.5 | erfüllt |
| 1000 Stationen, 50/s | 3 | even | 3000 | 3000 | 3000 | 3000 | 0 | 100.0 % | 0.2 | 53.4 | 9.2 | 9.4 | 116.7 | erfüllt |
| 1000 Stationen, 150/s | 1 | even | 9000 | 9000 | 9000 | 9000 | 0 | 99.98 % | 0.3 | 196.4 | 8.5 | 8.6 | 350.2 | Messpunkt (keine Zusage) |
| 1000 Stationen, 150/s | 2 | even | 9000 | 9000 | 9000 | 9000 | 0 | 100.0 % | 0.3 | 160.6 | 8.5 | 8.7 | 211.5 | Messpunkt (keine Zusage) |
| 1000 Stationen, 150/s | 3 | even | 9000 | 9000 | 9000 | 9000 | 0 | 99.98 % | 0.3 | 184.7 | 11.4 | 11.7 | 360.8 | Messpunkt (keine Zusage) |
| 1000 Stationen, 150/s | 1 | burst | 9000 | 9000 | 9000 | 9000 | 0 | 99.82 % | 86.5 | 278.5 | 84.6 | 112.1 | 446.5 | Messpunkt (keine Zusage) |
| 1000 Stationen, 150/s | 2 | burst | 9000 | 9000 | 9000 | 9000 | 0 | 99.73 % | 89.7 | 322.9 | 85.6 | 116.6 | 462.8 | Messpunkt (keine Zusage) |
| 1000 Stationen, 150/s | 3 | burst | 9000 | 9000 | 9000 | 9000 | 0 | 99.66 % | 88.5 | 336.4 | 84.9 | 116.2 | 578.5 | Messpunkt (keine Zusage) |

**Demo-Schwelle:** bei 50 angebotenen Events/s mindestens 99 % innerhalb von 250 ms ab Sollzeit und nach dem Nachlauf keine fehlenden IDs. Ergebnis: erfüllt in 6 von 6 Läufen mit 50/s (jeweils 0 fehlende IDs). Die 150/s-Läufe sind Messpunkte, keine Zusage.

- Gleichmäßige Läufe: Startverzug p95 höchstens 0.3 ms, ACK p95 höchstens 11.4 ms, Sollzeit p95 höchstens 11.7 ms.
- Schubläufe: Startverzug p95 höchstens 89.7 ms, ACK p95 höchstens 85.6 ms, Sollzeit p95 höchstens 116.6 ms; Fristquote 99.66–99.82 %.

## Startverzug, Bestätigung und Sollzeit

Die früheren Berichte nannten nur die HTTP-Antwortzeit ab tatsächlichem Beginn. Ein Aufruf konnte deshalb schnell wirken, obwohl das Ereignis lange in der Warteschlange des Lastgenerators hing. Die folgende Tabelle trennt beide Anteile:

| Profil | Wdh. | Startverzug p50 | Startverzug p95 | ACK p50 | ACK p95 | Sollzeit p50 | Sollzeit p95 |
|---|---|---|---|---|---|---|---|
| 100 Stationen, 50/s | 1 | 0.1 | 0.2 | 8.5 | 9.8 | 8.6 | 9.9 |
| 100 Stationen, 50/s | 2 | 0.1 | 0.2 | 8.3 | 9.7 | 8.4 | 9.8 |
| 100 Stationen, 50/s | 3 | 0.1 | 0.2 | 8.3 | 9.6 | 8.4 | 9.7 |
| 100 Stationen, 150/s | 1 | 0.1 | 0.3 | 8.7 | 11.2 | 8.8 | 11.5 |
| 100 Stationen, 150/s | 2 | 0.1 | 0.3 | 8.0 | 10.2 | 8.1 | 10.5 |
| 100 Stationen, 150/s | 3 | 0.1 | 0.3 | 7.1 | 9.1 | 7.3 | 9.3 |
| 1000 Stationen, 50/s | 1 | 0.2 | 0.2 | 8.2 | 9.1 | 8.4 | 9.3 |
| 1000 Stationen, 50/s | 2 | 0.1 | 0.2 | 8.2 | 9.8 | 8.3 | 9.9 |
| 1000 Stationen, 50/s | 3 | 0.1 | 0.2 | 8.3 | 9.2 | 8.5 | 9.4 |
| 1000 Stationen, 150/s | 1 | 0.1 | 0.3 | 6.7 | 8.5 | 6.8 | 8.6 |
| 1000 Stationen, 150/s | 2 | 0.1 | 0.3 | 6.8 | 8.5 | 7.1 | 8.7 |
| 1000 Stationen, 150/s | 3 | 0.1 | 0.3 | 8.7 | 11.4 | 8.8 | 11.7 |
| 1000 Stationen, 150/s | 1 | 44.8 | 86.5 | 7.4 | 84.6 | 59.4 | 112.1 |
| 1000 Stationen, 150/s | 2 | 45.9 | 89.7 | 7.8 | 85.6 | 61.2 | 116.6 |
| 1000 Stationen, 150/s | 3 | 44.9 | 88.5 | 7.7 | 84.9 | 60.3 | 116.2 |

## Gleichmäßig gegen kurze Schübe

- gleichmäßig: Fristquote 99.98–100.0 %, Startverzug p95 0.3 ms, fehlende IDs 0.
- Schübe: Fristquote 99.66–99.82 %, Startverzug p95 89.7 ms, fehlende IDs 0.

Beide Muster bieten dieselben IDs und dieselbe Gesamtmenge an; nur die Verteilung über die Zeit unterscheidet sich. Der Unterschied zeigt sich im Startverzug, nicht in der ACK-Zeit.

## Datenalter der angezeigten Kanäle

Betrachtungszeit minus jüngste brauchbare Quellzeit je Kanal, gemessen nach dem Nachlauf. Ohne brauchbare Quellzeit bleibt das Alter `unbekannt` und wird nicht als 0 ms gezählt.

| Profil | Wdh. | Kanäle | mit Quellzeit | unbekannt | ohne Wert | veraltet | Alter p50 (s) | Alter p95 (s) |
|---|---|---|---|---|---|---|---|---|
| 100 Stationen, 50/s | 1 | 100 | 100 | 0 | 0 | 0 | 3.049 | 3.949 |
| 100 Stationen, 50/s | 2 | 100 | 100 | 0 | 0 | 0 | 3.044 | 3.944 |
| 100 Stationen, 50/s | 3 | 100 | 100 | 0 | 0 | 0 | 3.017 | 3.917 |
| 100 Stationen, 150/s | 1 | 100 | 100 | 0 | 0 | 0 | 2.466 | 2.766 |
| 100 Stationen, 150/s | 2 | 100 | 100 | 0 | 0 | 0 | 2.475 | 2.775 |
| 100 Stationen, 150/s | 3 | 100 | 100 | 0 | 0 | 0 | 2.468 | 2.768 |
| 1000 Stationen, 50/s | 1 | 1000 | 1000 | 0 | 0 | 0 | 12.054 | 21.054 |
| 1000 Stationen, 50/s | 2 | 1000 | 1000 | 0 | 0 | 0 | 12.053 | 21.053 |
| 1000 Stationen, 50/s | 3 | 1000 | 1000 | 0 | 0 | 0 | 12.052 | 21.052 |
| 1000 Stationen, 150/s | 1 | 1000 | 1000 | 0 | 0 | 0 | 5.467 | 8.467 |
| 1000 Stationen, 150/s | 2 | 1000 | 1000 | 0 | 0 | 0 | 5.473 | 8.473 |
| 1000 Stationen, 150/s | 3 | 1000 | 1000 | 0 | 0 | 0 | 5.49 | 8.49 |
| 1000 Stationen, 150/s | 1 | 1000 | 1000 | 0 | 0 | 0 | 5.304 | 8.304 |
| 1000 Stationen, 150/s | 2 | 1000 | 1000 | 0 | 0 | 0 | 5.31 | 8.31 |
| 1000 Stationen, 150/s | 3 | 1000 | 1000 | 0 | 0 | 0 | 5.294 | 8.294 |

## Betriebskosten und Datenmengen

| Profil | Wdh. | Ereignisgröße (B) | angeboten (B/s) | gespeichert (B/s) | Export (MiB) | Export (s) | Import (s) | Zusammenfassung (s) | DB (MiB) |
|---|---|---|---|---|---|---|---|---|---|
| 100 Stationen, 50/s | 1 | 257 | 12865 | 10884 | 1.44 | 0.5 | 0.79 | 0.207 | 3.8 |
| 100 Stationen, 50/s | 2 | 257 | 12865 | 10884 | 1.44 | 0.49 | 0.7 | 0.178 | 3.8 |
| 100 Stationen, 50/s | 3 | 257 | 12866 | 10884 | 1.44 | 0.67 | 0.76 | 0.174 | 3.8 |
| 100 Stationen, 150/s | 1 | 258 | 38664 | 32682 | 4.29 | 1.77 | 2.42 | 0.388 | 11.4 |
| 100 Stationen, 150/s | 2 | 258 | 38662 | 32681 | 4.29 | 1.34 | 2.17 | 0.381 | 11.4 |
| 100 Stationen, 150/s | 3 | 258 | 38663 | 32681 | 4.29 | 1.45 | 1.98 | 0.38 | 11.4 |
| 1000 Stationen, 50/s | 1 | 257 | 12865 | 10884 | 1.61 | 0.57 | 0.76 | 0.796 | 4.2 |
| 1000 Stationen, 50/s | 2 | 257 | 12865 | 10883 | 1.61 | 0.53 | 0.81 | 0.823 | 4.2 |
| 1000 Stationen, 50/s | 3 | 257 | 12865 | 10884 | 1.61 | 0.48 | 0.83 | 0.813 | 4.2 |
| 1000 Stationen, 150/s | 1 | 258 | 38664 | 32683 | 4.45 | 1.48 | 2.28 | 0.976 | 11.7 |
| 1000 Stationen, 150/s | 2 | 258 | 38663 | 32681 | 4.46 | 1.9 | 2.19 | 1.018 | 11.7 |
| 1000 Stationen, 150/s | 3 | 258 | 38661 | 32680 | 4.45 | 1.64 | 2.26 | 1.025 | 11.7 |
| 1000 Stationen, 150/s | 1 | 258 | 38689 | 32703 | 4.45 | 1.49 | 2.16 | 1.015 | 11.6 |
| 1000 Stationen, 150/s | 2 | 258 | 38695 | 32709 | 4.46 | 1.71 | 2.22 | 1.012 | 11.7 |
| 1000 Stationen, 150/s | 3 | 258 | 38682 | 32697 | 4.46 | 1.39 | 2.41 | 1.009 | 11.6 |

## Blockierter Worker (Simulation)

**SIMULATION eines blockierten Workers, kein Messwert am Dienst** — ein Worker hält 1,0 s an, 200 IDs bei 100/s, Frist 250 ms, ACK je 5 ms.

| Fall | ACK p95 (ms) | max. Startverzug (ms) | Fristquote | verspätet | Fehler |
|---|---|---|---|---|---|
| kein Block | 5.0 | 0.0 | 100.0 % | 0 | 0 |
| ein Worker blockiert | 5.0 | 1000.0 | 24.5 % | 151 | 0 |

Der Startverzug wächst, während die HTTP-Bestätigung schnell bleibt — die Statistik ohne Sollzeit hätte diesen Fall als unauffällig gemeldet.

## Faire Warteschlange (Simulation)

**SIMULATION der Ansichtswarteschlange, kein Messwert am Dienst** — 2 Quellen, 60 laute Ereignisse je 40 ms Schub, ein leises Ereignis kurz dahinter, Frist 20 ms. Der Rohjournal bleibt vollständig; nur die Ansichtswarteschlange wird verglichen.

| Verfahren | Quantum (B) | Fristquote gesamt | p95 Wartezeit (ms) | Fristquote laut | Fristquote leise | zusammengelegt |
|---|---|---|---|---|---|---|
| fifo | 2000 | 65.57 % | 28.9 | 66.67 % | 0.0 % | 0 |
| latest | 2000 | 100.0 % | 1.4 | 100.0 % | 100.0 % | 6960 |
| round-robin | 2000 | 65.57 % | 28.9 | 65.0 % | 100.0 % | 0 |
| drr | 2000 | 65.57 % | 28.9 | 65.0 % | 100.0 % | 0 |
| drr | 4000 | 65.57 % | 28.9 | 65.83 % | 50.0 % | 0 |

Bei FIFO wartet die leise Quelle hinter dem gesamten Schub der lauten und wird verspätet. Round Robin und Deficit Round Robin bedienen sie im nächsten Zug; beim Zusammenlegen bleibt nur der jeweils jüngste Wert je Kanal sichtbar. Die Größe des Quantums bestimmt, wie lange eine leise Quelle höchstens warten muss — 4.000 B reichten hier nicht mehr für die Frist.

## Im Dashboard

Derselbe Lauf landet mit `--publish http://127.0.0.1:8765` als Artefakt in der Datenbank (Schema 3, Tabelle `measurements`) und erscheint im Tab **Messung** des Dashboards: Kennzahlen (Fristquote, gespeichert/angeboten, fehlende IDs, Startverzug, ACK, Sollzeit, Datenalter), eine Zeile je Lauf mit Urteil, dazu die beiden Simulationsblöcke. Fehlt ein Artefakt, nennt der Tab den Befehl statt Zahlen. Die Anzeige ist Teil des Laptopdienstes, keine Messung der Browserdarstellung.

## Offene Zustellung (Fehlerpfad)

Ein künstlicher Timeout nach erfolgreicher Speicherung und ein temporärer Schreibfehler werden in `src/test_measurement.py` nachgestellt: dieselbe `captureId` wird wiederverwendet, am Ende steht genau eine gespeicherte Zeile, und eine offene Zustellung bleibt als solche sichtbar. Keine Fehler werden in eine laufende Teamerfassung injiziert.

## Grenzen

- Synthetische HTTP-Aufrufe an einen Laptopdienst auf Loopback. Kein USB, kein Sensor, kein Funk.
- Kein Browser im Messpfad: die Anzeige ist nicht Teil dieser Zahlen.
- Ein Durchlauf je Profil misst einen Zustand des Rechners; Hintergrundlast ist nicht kontrolliert.
- Die Simulationsblöcke sind Rechenmodelle, keine Messungen am laufenden Dienst.

```json
[
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 18:59:03",
  "commit": "27de2488c9ee",
  "profile": "100 Stationen, 50/s",
  "repeat": 1,
  "pattern": "even",
  "parameters": {
   "stations": 100,
   "targetRate": 50.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 3000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 59.99,
   "offeredRate": 50.0,
   "achievedRate": 50.0,
   "offered": 3000,
   "started": 3000,
   "confirmed": 3000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 3000,
   "late": 0,
   "deadlineMs": 250.0,
   "hitRate": 1.0,
   "hitRatePct": 100.0,
   "denominator": 3000,
   "maxBacklogMs": 63.4,
   "startDelayMs": {
    "count": 3000,
    "p50": 0.1,
    "p95": 0.2,
    "p99": 0.2,
    "max": 63.4,
    "mean": 0.2
   },
   "ackMs": {
    "count": 3000,
    "p50": 8.5,
    "p95": 9.8,
    "p99": 11.9,
    "max": 86.0,
    "mean": 8.6
   },
   "sojournMs": {
    "count": 3000,
    "p50": 8.6,
    "p95": 9.9,
    "p99": 12.3,
    "max": 149.4,
    "mean": 8.7
   },
   "latencyMs": {
    "count": 3000,
    "p50": 8.5,
    "p95": 9.8,
    "p99": 11.9,
    "max": 86.0,
    "mean": 8.6
   },
   "status": {
    "201": 3000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 257,
    "offered": 771780,
    "stored": 652890,
    "offeredPerSecond": 12865,
    "storedPerSecond": 10884
   },
   "hitRateByStation": {
    "stations": 100,
    "minPct": 100.0,
    "below99": 0
   }
  },
  "store": {
   "stored": 3000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.207,
   "pythonPeakMiB": 1.4,
   "met": 100,
   "denominator": 100
  },
  "journalPageSeconds": 0.004,
  "export": {
   "bytes": 1512120,
   "seconds": 0.5,
   "pythonPeakMiB": 4.0
  },
  "import": {
   "events": 3000,
   "seconds": 0.79,
   "pythonPeakMiB": 8.9
  },
  "databaseBytes": 4034560,
  "freshness": {
   "channels": 100,
   "dated": 100,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 100,
    "p50": 3.049,
    "p95": 3.949,
    "p99": 4.029,
    "max": 4.049,
    "mean": 3.059
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:00:07",
  "commit": "27de2488c9ee",
  "profile": "100 Stationen, 50/s",
  "repeat": 2,
  "pattern": "even",
  "parameters": {
   "stations": 100,
   "targetRate": 50.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 3000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 59.99,
   "offeredRate": 50.0,
   "achievedRate": 50.0,
   "offered": 3000,
   "started": 3000,
   "confirmed": 3000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 3000,
   "late": 0,
   "deadlineMs": 250.0,
   "hitRate": 1.0,
   "hitRatePct": 100.0,
   "denominator": 3000,
   "maxBacklogMs": 55.7,
   "startDelayMs": {
    "count": 3000,
    "p50": 0.1,
    "p95": 0.2,
    "p99": 0.2,
    "max": 55.7,
    "mean": 0.1
   },
   "ackMs": {
    "count": 3000,
    "p50": 8.3,
    "p95": 9.7,
    "p99": 11.9,
    "max": 57.3,
    "mean": 8.4
   },
   "sojournMs": {
    "count": 3000,
    "p50": 8.4,
    "p95": 9.8,
    "p99": 12.3,
    "max": 112.0,
    "mean": 8.5
   },
   "latencyMs": {
    "count": 3000,
    "p50": 8.3,
    "p95": 9.7,
    "p99": 11.9,
    "max": 57.3,
    "mean": 8.4
   },
   "status": {
    "201": 3000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 257,
    "offered": 771780,
    "stored": 652890,
    "offeredPerSecond": 12865,
    "storedPerSecond": 10884
   },
   "hitRateByStation": {
    "stations": 100,
    "minPct": 100.0,
    "below99": 0
   }
  },
  "store": {
   "stored": 3000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.178,
   "pythonPeakMiB": 1.4,
   "met": 100,
   "denominator": 100
  },
  "journalPageSeconds": 0.007,
  "export": {
   "bytes": 1512062,
   "seconds": 0.49,
   "pythonPeakMiB": 4.0
  },
  "import": {
   "events": 3000,
   "seconds": 0.7,
   "pythonPeakMiB": 8.9
  },
  "databaseBytes": 4034560,
  "freshness": {
   "channels": 100,
   "dated": 100,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 100,
    "p50": 3.044,
    "p95": 3.944,
    "p99": 4.024,
    "max": 4.044,
    "mean": 3.054
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:01:11",
  "commit": "27de2488c9ee",
  "profile": "100 Stationen, 50/s",
  "repeat": 3,
  "pattern": "even",
  "parameters": {
   "stations": 100,
   "targetRate": 50.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 3000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 59.99,
   "offeredRate": 50.0,
   "achievedRate": 50.0,
   "offered": 3000,
   "started": 3000,
   "confirmed": 3000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 3000,
   "late": 0,
   "deadlineMs": 250.0,
   "hitRate": 1.0,
   "hitRatePct": 100.0,
   "denominator": 3000,
   "maxBacklogMs": 67.4,
   "startDelayMs": {
    "count": 3000,
    "p50": 0.1,
    "p95": 0.2,
    "p99": 0.2,
    "max": 67.4,
    "mean": 0.2
   },
   "ackMs": {
    "count": 3000,
    "p50": 8.3,
    "p95": 9.6,
    "p99": 11.3,
    "max": 52.3,
    "mean": 8.4
   },
   "sojournMs": {
    "count": 3000,
    "p50": 8.4,
    "p95": 9.7,
    "p99": 11.5,
    "max": 110.2,
    "mean": 8.6
   },
   "latencyMs": {
    "count": 3000,
    "p50": 8.3,
    "p95": 9.6,
    "p99": 11.3,
    "max": 52.3,
    "mean": 8.4
   },
   "status": {
    "201": 3000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 257,
    "offered": 771780,
    "stored": 652890,
    "offeredPerSecond": 12866,
    "storedPerSecond": 10884
   },
   "hitRateByStation": {
    "stations": 100,
    "minPct": 100.0,
    "below99": 0
   }
  },
  "store": {
   "stored": 3000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.174,
   "pythonPeakMiB": 1.4,
   "met": 100,
   "denominator": 100
  },
  "journalPageSeconds": 0.004,
  "export": {
   "bytes": 1512071,
   "seconds": 0.67,
   "pythonPeakMiB": 4.0
  },
  "import": {
   "events": 3000,
   "seconds": 0.76,
   "pythonPeakMiB": 8.9
  },
  "databaseBytes": 4034560,
  "freshness": {
   "channels": 100,
   "dated": 100,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 100,
    "p50": 3.017,
    "p95": 3.917,
    "p99": 3.997,
    "max": 4.017,
    "mean": 3.027
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:02:18",
  "commit": "27de2488c9ee",
  "profile": "100 Stationen, 150/s",
  "repeat": 1,
  "pattern": "even",
  "parameters": {
   "stations": 100,
   "targetRate": 150.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 9000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 60.0,
   "offeredRate": 150.0,
   "achievedRate": 150.0,
   "offered": 9000,
   "started": 9000,
   "confirmed": 9000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 8998,
   "late": 2,
   "deadlineMs": 250.0,
   "hitRate": 0.9997777777777778,
   "hitRatePct": 99.98,
   "denominator": 9000,
   "maxBacklogMs": 180.1,
   "startDelayMs": {
    "count": 9000,
    "p50": 0.1,
    "p95": 0.3,
    "p99": 0.5,
    "max": 180.1,
    "mean": 0.7
   },
   "ackMs": {
    "count": 9000,
    "p50": 8.7,
    "p95": 11.2,
    "p99": 14.0,
    "max": 273.1,
    "mean": 8.7
   },
   "sojournMs": {
    "count": 9000,
    "p50": 8.8,
    "p95": 11.5,
    "p99": 16.6,
    "max": 387.0,
    "mean": 9.4
   },
   "latencyMs": {
    "count": 9000,
    "p50": 8.7,
    "p95": 11.2,
    "p99": 14.0,
    "max": 273.1,
    "mean": 8.7
   },
   "status": {
    "201": 9000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 258,
    "offered": 2319780,
    "stored": 1960890,
    "offeredPerSecond": 38664,
    "storedPerSecond": 32682
   },
   "hitRateByStation": {
    "stations": 100,
    "minPct": 98.89,
    "below99": 2
   }
  },
  "store": {
   "stored": 9000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.388,
   "pythonPeakMiB": 1.4,
   "met": 100,
   "denominator": 100
  },
  "journalPageSeconds": 0.004,
  "export": {
   "bytes": 4502967,
   "seconds": 1.77,
   "pythonPeakMiB": 10.2
  },
  "import": {
   "events": 9000,
   "seconds": 2.42,
   "pythonPeakMiB": 23.9
  },
  "databaseBytes": 11948032,
  "freshness": {
   "channels": 100,
   "dated": 100,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 100,
    "p50": 2.466,
    "p95": 2.766,
    "p99": 2.793,
    "max": 2.799,
    "mean": 2.469
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:03:25",
  "commit": "27de2488c9ee",
  "profile": "100 Stationen, 150/s",
  "repeat": 2,
  "pattern": "even",
  "parameters": {
   "stations": 100,
   "targetRate": 150.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 9000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 60.0,
   "offeredRate": 150.0,
   "achievedRate": 150.0,
   "offered": 9000,
   "started": 9000,
   "confirmed": 9000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 8998,
   "late": 2,
   "deadlineMs": 250.0,
   "hitRate": 0.9997777777777778,
   "hitRatePct": 99.98,
   "denominator": 9000,
   "maxBacklogMs": 187.1,
   "startDelayMs": {
    "count": 9000,
    "p50": 0.1,
    "p95": 0.3,
    "p99": 0.6,
    "max": 187.1,
    "mean": 0.8
   },
   "ackMs": {
    "count": 9000,
    "p50": 8.0,
    "p95": 10.2,
    "p99": 12.9,
    "max": 418.6,
    "mean": 8.2
   },
   "sojournMs": {
    "count": 9000,
    "p50": 8.1,
    "p95": 10.5,
    "p99": 18.3,
    "max": 523.4,
    "mean": 9.0
   },
   "latencyMs": {
    "count": 9000,
    "p50": 8.0,
    "p95": 10.2,
    "p99": 12.9,
    "max": 418.6,
    "mean": 8.2
   },
   "status": {
    "201": 9000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 258,
    "offered": 2319780,
    "stored": 1960890,
    "offeredPerSecond": 38662,
    "storedPerSecond": 32681
   },
   "hitRateByStation": {
    "stations": 100,
    "minPct": 98.89,
    "below99": 2
   }
  },
  "store": {
   "stored": 9000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.381,
   "pythonPeakMiB": 1.4,
   "met": 100,
   "denominator": 100
  },
  "journalPageSeconds": 0.004,
  "export": {
   "bytes": 4502954,
   "seconds": 1.34,
   "pythonPeakMiB": 10.4
  },
  "import": {
   "events": 9000,
   "seconds": 2.17,
   "pythonPeakMiB": 23.9
  },
  "databaseBytes": 11948032,
  "freshness": {
   "channels": 100,
   "dated": 100,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 100,
    "p50": 2.475,
    "p95": 2.775,
    "p99": 2.802,
    "max": 2.809,
    "mean": 2.478
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:04:32",
  "commit": "27de2488c9ee",
  "profile": "100 Stationen, 150/s",
  "repeat": 3,
  "pattern": "even",
  "parameters": {
   "stations": 100,
   "targetRate": 150.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 9000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 60.0,
   "offeredRate": 150.0,
   "achievedRate": 150.0,
   "offered": 9000,
   "started": 9000,
   "confirmed": 9000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 8998,
   "late": 2,
   "deadlineMs": 250.0,
   "hitRate": 0.9997777777777778,
   "hitRatePct": 99.98,
   "denominator": 9000,
   "maxBacklogMs": 222.4,
   "startDelayMs": {
    "count": 9000,
    "p50": 0.1,
    "p95": 0.3,
    "p99": 1.8,
    "max": 222.4,
    "mean": 1.1
   },
   "ackMs": {
    "count": 9000,
    "p50": 7.1,
    "p95": 9.1,
    "p99": 11.9,
    "max": 461.7,
    "mean": 7.4
   },
   "sojournMs": {
    "count": 9000,
    "p50": 7.3,
    "p95": 9.3,
    "p99": 23.5,
    "max": 549.2,
    "mean": 8.6
   },
   "latencyMs": {
    "count": 9000,
    "p50": 7.1,
    "p95": 9.1,
    "p99": 11.9,
    "max": 461.7,
    "mean": 7.4
   },
   "status": {
    "201": 9000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 258,
    "offered": 2319780,
    "stored": 1960890,
    "offeredPerSecond": 38663,
    "storedPerSecond": 32681
   },
   "hitRateByStation": {
    "stations": 100,
    "minPct": 98.89,
    "below99": 2
   }
  },
  "store": {
   "stored": 9000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.38,
   "pythonPeakMiB": 1.4,
   "met": 100,
   "denominator": 100
  },
  "journalPageSeconds": 0.004,
  "export": {
   "bytes": 4502886,
   "seconds": 1.45,
   "pythonPeakMiB": 10.3
  },
  "import": {
   "events": 9000,
   "seconds": 1.98,
   "pythonPeakMiB": 23.9
  },
  "databaseBytes": 11927552,
  "freshness": {
   "channels": 100,
   "dated": 100,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 100,
    "p50": 2.468,
    "p95": 2.768,
    "p99": 2.794,
    "max": 2.801,
    "mean": 2.471
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:05:36",
  "commit": "27de2488c9ee",
  "profile": "1000 Stationen, 50/s",
  "repeat": 1,
  "pattern": "even",
  "parameters": {
   "stations": 1000,
   "targetRate": 50.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 3000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 59.99,
   "offeredRate": 50.0,
   "achievedRate": 50.0,
   "offered": 3000,
   "started": 3000,
   "confirmed": 3000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 3000,
   "late": 0,
   "deadlineMs": 250.0,
   "hitRate": 1.0,
   "hitRatePct": 100.0,
   "denominator": 3000,
   "maxBacklogMs": 55.6,
   "startDelayMs": {
    "count": 3000,
    "p50": 0.2,
    "p95": 0.2,
    "p99": 0.3,
    "max": 55.6,
    "mean": 0.2
   },
   "ackMs": {
    "count": 3000,
    "p50": 8.2,
    "p95": 9.1,
    "p99": 9.9,
    "max": 71.2,
    "mean": 8.3
   },
   "sojournMs": {
    "count": 3000,
    "p50": 8.4,
    "p95": 9.3,
    "p99": 10.5,
    "max": 119.9,
    "mean": 8.5
   },
   "latencyMs": {
    "count": 3000,
    "p50": 8.2,
    "p95": 9.1,
    "p99": 9.9,
    "max": 71.2,
    "mean": 8.3
   },
   "status": {
    "201": 3000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 257,
    "offered": 771780,
    "stored": 652890,
    "offeredPerSecond": 12865,
    "storedPerSecond": 10884
   },
   "hitRateByStation": {
    "stations": 1000,
    "minPct": 100.0,
    "below99": 0
   }
  },
  "store": {
   "stored": 3000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.796,
   "pythonPeakMiB": 13.4,
   "met": 1000,
   "denominator": 1000
  },
  "journalPageSeconds": 0.011,
  "export": {
   "bytes": 1683161,
   "seconds": 0.57,
   "pythonPeakMiB": 11.1
  },
  "import": {
   "events": 3000,
   "seconds": 0.76,
   "pythonPeakMiB": 16.8
  },
  "databaseBytes": 4362240,
  "freshness": {
   "channels": 1000,
   "dated": 1000,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 1000,
    "p50": 12.054,
    "p95": 21.054,
    "p99": 21.854,
    "max": 22.054,
    "mean": 12.064
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:06:41",
  "commit": "27de2488c9ee",
  "profile": "1000 Stationen, 50/s",
  "repeat": 2,
  "pattern": "even",
  "parameters": {
   "stations": 1000,
   "targetRate": 50.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 3000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 59.99,
   "offeredRate": 50.0,
   "achievedRate": 50.0,
   "offered": 3000,
   "started": 3000,
   "confirmed": 3000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 3000,
   "late": 0,
   "deadlineMs": 250.0,
   "hitRate": 1.0,
   "hitRatePct": 100.0,
   "denominator": 3000,
   "maxBacklogMs": 52.1,
   "startDelayMs": {
    "count": 3000,
    "p50": 0.1,
    "p95": 0.2,
    "p99": 0.3,
    "max": 52.1,
    "mean": 0.2
   },
   "ackMs": {
    "count": 3000,
    "p50": 8.2,
    "p95": 9.8,
    "p99": 11.6,
    "max": 37.4,
    "mean": 8.1
   },
   "sojournMs": {
    "count": 3000,
    "p50": 8.3,
    "p95": 9.9,
    "p99": 11.8,
    "max": 89.5,
    "mean": 8.3
   },
   "latencyMs": {
    "count": 3000,
    "p50": 8.2,
    "p95": 9.8,
    "p99": 11.6,
    "max": 37.4,
    "mean": 8.1
   },
   "status": {
    "201": 3000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 257,
    "offered": 771780,
    "stored": 652890,
    "offeredPerSecond": 12865,
    "storedPerSecond": 10883
   },
   "hitRateByStation": {
    "stations": 1000,
    "minPct": 100.0,
    "below99": 0
   }
  },
  "store": {
   "stored": 3000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.823,
   "pythonPeakMiB": 13.4,
   "met": 1000,
   "denominator": 1000
  },
  "journalPageSeconds": 0.016,
  "export": {
   "bytes": 1683188,
   "seconds": 0.53,
   "pythonPeakMiB": 11.1
  },
  "import": {
   "events": 3000,
   "seconds": 0.81,
   "pythonPeakMiB": 16.8
  },
  "databaseBytes": 4362240,
  "freshness": {
   "channels": 1000,
   "dated": 1000,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 1000,
    "p50": 12.053,
    "p95": 21.053,
    "p99": 21.853,
    "max": 22.053,
    "mean": 12.063
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:07:46",
  "commit": "27de2488c9ee",
  "profile": "1000 Stationen, 50/s",
  "repeat": 3,
  "pattern": "even",
  "parameters": {
   "stations": 1000,
   "targetRate": 50.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 3000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 59.99,
   "offeredRate": 50.0,
   "achievedRate": 50.0,
   "offered": 3000,
   "started": 3000,
   "confirmed": 3000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 3000,
   "late": 0,
   "deadlineMs": 250.0,
   "hitRate": 1.0,
   "hitRatePct": 100.0,
   "denominator": 3000,
   "maxBacklogMs": 53.4,
   "startDelayMs": {
    "count": 3000,
    "p50": 0.1,
    "p95": 0.2,
    "p99": 0.2,
    "max": 53.4,
    "mean": 0.2
   },
   "ackMs": {
    "count": 3000,
    "p50": 8.3,
    "p95": 9.2,
    "p99": 10.2,
    "max": 70.7,
    "mean": 8.4
   },
   "sojournMs": {
    "count": 3000,
    "p50": 8.5,
    "p95": 9.4,
    "p99": 10.5,
    "max": 116.7,
    "mean": 8.6
   },
   "latencyMs": {
    "count": 3000,
    "p50": 8.3,
    "p95": 9.2,
    "p99": 10.2,
    "max": 70.7,
    "mean": 8.4
   },
   "status": {
    "201": 3000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 257,
    "offered": 771780,
    "stored": 652890,
    "offeredPerSecond": 12865,
    "storedPerSecond": 10884
   },
   "hitRateByStation": {
    "stations": 1000,
    "minPct": 100.0,
    "below99": 0
   }
  },
  "store": {
   "stored": 3000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.813,
   "pythonPeakMiB": 13.4,
   "met": 1000,
   "denominator": 1000
  },
  "journalPageSeconds": 0.016,
  "export": {
   "bytes": 1683165,
   "seconds": 0.48,
   "pythonPeakMiB": 11.1
  },
  "import": {
   "events": 3000,
   "seconds": 0.83,
   "pythonPeakMiB": 16.8
  },
  "databaseBytes": 4362240,
  "freshness": {
   "channels": 1000,
   "dated": 1000,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 1000,
    "p50": 12.052,
    "p95": 21.052,
    "p99": 21.852,
    "max": 22.052,
    "mean": 12.062
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:08:53",
  "commit": "27de2488c9ee",
  "profile": "1000 Stationen, 150/s",
  "repeat": 1,
  "pattern": "even",
  "parameters": {
   "stations": 1000,
   "targetRate": 150.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 9000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 60.0,
   "offeredRate": 150.0,
   "achievedRate": 150.0,
   "offered": 9000,
   "started": 9000,
   "confirmed": 9000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 8998,
   "late": 2,
   "deadlineMs": 250.0,
   "hitRate": 0.9997777777777778,
   "hitRatePct": 99.98,
   "denominator": 9000,
   "maxBacklogMs": 196.4,
   "startDelayMs": {
    "count": 9000,
    "p50": 0.1,
    "p95": 0.3,
    "p99": 0.6,
    "max": 196.4,
    "mean": 0.9
   },
   "ackMs": {
    "count": 9000,
    "p50": 6.7,
    "p95": 8.5,
    "p99": 10.6,
    "max": 184.8,
    "mean": 7.1
   },
   "sojournMs": {
    "count": 9000,
    "p50": 6.8,
    "p95": 8.6,
    "p99": 13.3,
    "max": 350.2,
    "mean": 7.9
   },
   "latencyMs": {
    "count": 9000,
    "p50": 6.7,
    "p95": 8.5,
    "p99": 10.6,
    "max": 184.8,
    "mean": 7.1
   },
   "status": {
    "201": 9000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 258,
    "offered": 2319780,
    "stored": 1960890,
    "offeredPerSecond": 38664,
    "storedPerSecond": 32683
   },
   "hitRateByStation": {
    "stations": 1000,
    "minPct": 88.89,
    "below99": 2
   }
  },
  "store": {
   "stored": 9000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 0.976,
   "pythonPeakMiB": 13.4,
   "met": 1000,
   "denominator": 1000
  },
  "journalPageSeconds": 0.008,
  "export": {
   "bytes": 4670886,
   "seconds": 1.48,
   "pythonPeakMiB": 17.6
  },
  "import": {
   "events": 9000,
   "seconds": 2.28,
   "pythonPeakMiB": 31.9
  },
  "databaseBytes": 12226560,
  "freshness": {
   "channels": 1000,
   "dated": 1000,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 1000,
    "p50": 5.467,
    "p95": 8.467,
    "p99": 8.734,
    "max": 8.8,
    "mean": 5.471
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:10:01",
  "commit": "27de2488c9ee",
  "profile": "1000 Stationen, 150/s",
  "repeat": 2,
  "pattern": "even",
  "parameters": {
   "stations": 1000,
   "targetRate": 150.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 9000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 60.0,
   "offeredRate": 150.0,
   "achievedRate": 150.0,
   "offered": 9000,
   "started": 9000,
   "confirmed": 9000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 9000,
   "late": 0,
   "deadlineMs": 250.0,
   "hitRate": 1.0,
   "hitRatePct": 100.0,
   "denominator": 9000,
   "maxBacklogMs": 160.6,
   "startDelayMs": {
    "count": 9000,
    "p50": 0.1,
    "p95": 0.3,
    "p99": 0.5,
    "max": 160.6,
    "mean": 0.6
   },
   "ackMs": {
    "count": 9000,
    "p50": 6.8,
    "p95": 8.5,
    "p99": 11.0,
    "max": 123.6,
    "mean": 7.1
   },
   "sojournMs": {
    "count": 9000,
    "p50": 7.1,
    "p95": 8.7,
    "p99": 12.8,
    "max": 211.5,
    "mean": 7.7
   },
   "latencyMs": {
    "count": 9000,
    "p50": 6.8,
    "p95": 8.5,
    "p99": 11.0,
    "max": 123.6,
    "mean": 7.1
   },
   "status": {
    "201": 9000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 258,
    "offered": 2319780,
    "stored": 1960890,
    "offeredPerSecond": 38663,
    "storedPerSecond": 32681
   },
   "hitRateByStation": {
    "stations": 1000,
    "minPct": 100.0,
    "below99": 0
   }
  },
  "store": {
   "stored": 9000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 1.018,
   "pythonPeakMiB": 13.4,
   "met": 1000,
   "denominator": 1000
  },
  "journalPageSeconds": 0.008,
  "export": {
   "bytes": 4674026,
   "seconds": 1.9,
   "pythonPeakMiB": 17.6
  },
  "import": {
   "events": 9000,
   "seconds": 2.19,
   "pythonPeakMiB": 31.9
  },
  "databaseBytes": 12226560,
  "freshness": {
   "channels": 1000,
   "dated": 1000,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 1000,
    "p50": 5.473,
    "p95": 8.473,
    "p99": 8.74,
    "max": 8.806,
    "mean": 5.476
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:11:09",
  "commit": "27de2488c9ee",
  "profile": "1000 Stationen, 150/s",
  "repeat": 3,
  "pattern": "even",
  "parameters": {
   "stations": 1000,
   "targetRate": 150.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 9000,
   "pattern": "even",
   "burstSize": null,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 60.0,
   "offeredRate": 150.0,
   "achievedRate": 150.0,
   "offered": 9000,
   "started": 9000,
   "confirmed": 9000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 8998,
   "late": 2,
   "deadlineMs": 250.0,
   "hitRate": 0.9997777777777778,
   "hitRatePct": 99.98,
   "denominator": 9000,
   "maxBacklogMs": 184.7,
   "startDelayMs": {
    "count": 9000,
    "p50": 0.1,
    "p95": 0.3,
    "p99": 0.9,
    "max": 184.7,
    "mean": 0.8
   },
   "ackMs": {
    "count": 9000,
    "p50": 8.7,
    "p95": 11.4,
    "p99": 14.4,
    "max": 256.9,
    "mean": 8.7
   },
   "sojournMs": {
    "count": 9000,
    "p50": 8.8,
    "p95": 11.7,
    "p99": 18.3,
    "max": 360.8,
    "mean": 9.5
   },
   "latencyMs": {
    "count": 9000,
    "p50": 8.7,
    "p95": 11.4,
    "p99": 14.4,
    "max": 256.9,
    "mean": 8.7
   },
   "status": {
    "201": 9000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 258,
    "offered": 2319780,
    "stored": 1960890,
    "offeredPerSecond": 38661,
    "storedPerSecond": 32680
   },
   "hitRateByStation": {
    "stations": 1000,
    "minPct": 88.89,
    "below99": 2
   }
  },
  "store": {
   "stored": 9000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 1.025,
   "pythonPeakMiB": 13.4,
   "met": 1000,
   "denominator": 1000
  },
  "journalPageSeconds": 0.01,
  "export": {
   "bytes": 4671034,
   "seconds": 1.64,
   "pythonPeakMiB": 17.6
  },
  "import": {
   "events": 9000,
   "seconds": 2.26,
   "pythonPeakMiB": 31.9
  },
  "databaseBytes": 12230656,
  "freshness": {
   "channels": 1000,
   "dated": 1000,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 1000,
    "p50": 5.49,
    "p95": 8.49,
    "p99": 8.756,
    "max": 8.823,
    "mean": 5.493
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:12:16",
  "commit": "27de2488c9ee",
  "profile": "1000 Stationen, 150/s",
  "repeat": 1,
  "pattern": "burst",
  "parameters": {
   "stations": 1000,
   "targetRate": 150.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 9000,
   "pattern": "burst",
   "burstSize": 25,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 59.96,
   "offeredRate": 150.0,
   "achievedRate": 150.1,
   "offered": 9000,
   "started": 9000,
   "confirmed": 9000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 8984,
   "late": 16,
   "deadlineMs": 250.0,
   "hitRate": 0.9982222222222222,
   "hitRatePct": 99.82,
   "denominator": 9000,
   "maxBacklogMs": 278.5,
   "startDelayMs": {
    "count": 9000,
    "p50": 44.8,
    "p95": 86.5,
    "p99": 102.6,
    "max": 278.5,
    "mean": 44.7
   },
   "ackMs": {
    "count": 9000,
    "p50": 7.4,
    "p95": 84.6,
    "p99": 119.8,
    "max": 445.3,
    "mean": 16.3
   },
   "sojournMs": {
    "count": 9000,
    "p50": 59.4,
    "p95": 112.1,
    "p99": 145.7,
    "max": 446.5,
    "mean": 61.0
   },
   "latencyMs": {
    "count": 9000,
    "p50": 7.4,
    "p95": 84.6,
    "p99": 119.8,
    "max": 445.3,
    "mean": 16.3
   },
   "status": {
    "201": 9000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 258,
    "offered": 2319780,
    "stored": 1960890,
    "offeredPerSecond": 38689,
    "storedPerSecond": 32703
   },
   "hitRateByStation": {
    "stations": 1000,
    "minPct": 88.89,
    "below99": 16
   }
  },
  "store": {
   "stored": 9000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 1.015,
   "pythonPeakMiB": 13.5,
   "met": 1000,
   "denominator": 1000
  },
  "journalPageSeconds": 0.009,
  "export": {
   "bytes": 4670983,
   "seconds": 1.49,
   "pythonPeakMiB": 17.5
  },
  "import": {
   "events": 9000,
   "seconds": 2.16,
   "pythonPeakMiB": 31.9
  },
  "databaseBytes": 12214272,
  "freshness": {
   "channels": 1000,
   "dated": 1000,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 1000,
    "p50": 5.304,
    "p95": 8.304,
    "p99": 8.638,
    "max": 8.638,
    "mean": 5.387
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:13:24",
  "commit": "27de2488c9ee",
  "profile": "1000 Stationen, 150/s",
  "repeat": 2,
  "pattern": "burst",
  "parameters": {
   "stations": 1000,
   "targetRate": 150.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 9000,
   "pattern": "burst",
   "burstSize": 25,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 59.95,
   "offeredRate": 150.0,
   "achievedRate": 150.1,
   "offered": 9000,
   "started": 9000,
   "confirmed": 9000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 8976,
   "late": 24,
   "deadlineMs": 250.0,
   "hitRate": 0.9973333333333333,
   "hitRatePct": 99.73,
   "denominator": 9000,
   "maxBacklogMs": 322.9,
   "startDelayMs": {
    "count": 9000,
    "p50": 45.9,
    "p95": 89.7,
    "p99": 101.0,
    "max": 322.9,
    "mean": 46.2
   },
   "ackMs": {
    "count": 9000,
    "p50": 7.8,
    "p95": 85.6,
    "p99": 119.7,
    "max": 346.2,
    "mean": 16.9
   },
   "sojournMs": {
    "count": 9000,
    "p50": 61.2,
    "p95": 116.6,
    "p99": 145.8,
    "max": 462.8,
    "mean": 63.0
   },
   "latencyMs": {
    "count": 9000,
    "p50": 7.8,
    "p95": 85.6,
    "p99": 119.7,
    "max": 346.2,
    "mean": 16.9
   },
   "status": {
    "201": 9000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 258,
    "offered": 2319780,
    "stored": 1960890,
    "offeredPerSecond": 38695,
    "storedPerSecond": 32709
   },
   "hitRateByStation": {
    "stations": 1000,
    "minPct": 88.89,
    "below99": 24
   }
  },
  "store": {
   "stored": 9000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 1.012,
   "pythonPeakMiB": 13.5,
   "met": 1000,
   "denominator": 1000
  },
  "journalPageSeconds": 0.011,
  "export": {
   "bytes": 4673819,
   "seconds": 1.71,
   "pythonPeakMiB": 17.6
  },
  "import": {
   "events": 9000,
   "seconds": 2.22,
   "pythonPeakMiB": 32.0
  },
  "databaseBytes": 12222464,
  "freshness": {
   "channels": 1000,
   "dated": 1000,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 1000,
    "p50": 5.31,
    "p95": 8.31,
    "p99": 8.643,
    "max": 8.643,
    "mean": 5.393
   }
  },
  "prefill": null
 },
 {
  "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
  "date": "2026-11-28 19:14:31",
  "commit": "27de2488c9ee",
  "profile": "1000 Stationen, 150/s",
  "repeat": 3,
  "pattern": "burst",
  "parameters": {
   "stations": 1000,
   "targetRate": 150.0,
   "durationS": 60.0,
   "workers": 4,
   "events": 9000,
   "pattern": "burst",
   "burstSize": 25,
   "deadlineMs": 250.0,
   "drainS": 2.0,
   "retryOpen": false,
   "database": "neu angelegt"
  },
  "capture": {
   "seconds": 59.97,
   "offeredRate": 150.0,
   "achievedRate": 150.1,
   "offered": 9000,
   "started": 9000,
   "confirmed": 9000,
   "failed": 0,
   "notStarted": 0,
   "inTime": 8969,
   "late": 31,
   "deadlineMs": 250.0,
   "hitRate": 0.9965555555555555,
   "hitRatePct": 99.66,
   "denominator": 9000,
   "maxBacklogMs": 336.4,
   "startDelayMs": {
    "count": 9000,
    "p50": 44.9,
    "p95": 88.5,
    "p99": 99.2,
    "max": 336.4,
    "mean": 45.6
   },
   "ackMs": {
    "count": 9000,
    "p50": 7.7,
    "p95": 84.9,
    "p99": 119.7,
    "max": 474.2,
    "mean": 16.6
   },
   "sojournMs": {
    "count": 9000,
    "p50": 60.3,
    "p95": 116.2,
    "p99": 145.4,
    "max": 578.5,
    "mean": 62.2
   },
   "latencyMs": {
    "count": 9000,
    "p50": 7.7,
    "p95": 84.9,
    "p99": 119.7,
    "max": 474.2,
    "mean": 16.6
   },
   "status": {
    "201": 9000
   },
   "errors": 0,
   "errorSample": [],
   "bytes": {
    "perEvent": 258,
    "offered": 2319780,
    "stored": 1960890,
    "offeredPerSecond": 38682,
    "storedPerSecond": 32697
   },
   "hitRateByStation": {
    "stations": 1000,
    "minPct": 88.89,
    "below99": 31
   }
  },
  "store": {
   "stored": 9000,
   "missingIds": 0,
   "missingSample": [],
   "confirmedButMissing": 0,
   "confirmedButMissingSample": [],
   "storedWithoutConfirmation": 0,
   "storedWithoutConfirmationSample": []
  },
  "retry": null,
  "summary": {
   "seconds": 1.009,
   "pythonPeakMiB": 13.5,
   "met": 1000,
   "denominator": 1000
  },
  "journalPageSeconds": 0.013,
  "export": {
   "bytes": 4673903,
   "seconds": 1.39,
   "pythonPeakMiB": 17.6
  },
  "import": {
   "events": 9000,
   "seconds": 2.41,
   "pythonPeakMiB": 31.9
  },
  "databaseBytes": 12214272,
  "freshness": {
   "channels": 1000,
   "dated": 1000,
   "unknown": 0,
   "missing": 0,
   "stale": 0,
   "ageS": {
    "count": 1000,
    "p50": 5.294,
    "p95": 8.294,
    "p99": 8.628,
    "max": 8.628,
    "mean": 5.378
   }
  },
  "prefill": null
 }
]
```
