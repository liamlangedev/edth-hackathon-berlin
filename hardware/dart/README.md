# Dart – Gehäuse-Prototyp für einen Sensorknoten (ESP32 + CC1101 + GPS)

> **Status: nicht Teil der Hackathon-Demo.** Ein Abwurf aus großer Höhe ist in Berlin ohne Genehmigung nicht erlaubt, und laut eigener Simulation fällt das Teil ohne Bremsschirm mit rund 77 m/s. Nicht drucken oder testen, bis das Team das ausdrücklich entschieden hat. Reproduzierbarkeits-Befunde: [docs/software-cad-review.md](../../docs/software-cad-review.md), Abschnitt C1/C2.

Stand: erster Prototyp, **noch nicht gedruckt und nicht getestet**. Alle Platinen- und Servomaße sind Annahmen.
Das Design weicht vom Tischgehäuse in `docs/mechanics-plan.md` (Branch `jan-mechanics`) ab; welche Variante gilt, muss das Team entscheiden.

![Vorschau](preview.png)

## Teile (`stl/`)

| Datei | Teil | Anzahl |
|---|---|---|
| `dart_nose.stl` | stumpfe Nase, 45 mm | 1 |
| `dart_mid.stl` | Elektronikrohr, 158 mm, mit Führungsrippen | 1 |
| `dart_tail.stl` | Heck: 4 Flossen, Servokopf, Fallschirmrohr | 1 |
| `dart_ring.stl` | Kupplungsring für die Nähte | 2 |
| `dart_sled.stl` | Elektronikschlitten | 1 |
| `dart_sep.stl` | Zwischenboden zwischen Servo und Schirmen | 1 |

Rumpf 42,8 × 36,8 mm, Länge 332 mm, Wand 0,9 mm, rund 80 g PLA. Alle Teile ohne Stützen, Nahtfläche auf dem Bett.
Zusätzlich: 8 × M3×6, Servo MG90S, 1,5-mm-Draht als Stift.

## Auslösung (ein Servo, zwei Stufen)

Der Servo zieht einen Drahtstift durch drei Backen.
1. Horn von +35° auf etwa 0°: die Ballonschlaufe ist frei, die Ballonschnur zieht den Bremsschirm heraus.
2. Horn auf −35°: die Schlaufe des Bremsschirms ist frei, der Bremsschirm zieht den Hauptschirm heraus.

Ohne Bremsschirm darf das Teil nicht fallen: frei fallend erreicht es laut Simulation rund 77 m/s.

## Skripte

```bash
pip install numpy trimesh manifold3d shapely rtree matplotlib
python3 make_dart.py out/          # erzeugt die STL
python3 check.py out/              # Passkontrolle + preview.png
python3 sim_descent.py .           # Sinkflug-Simulation -> sim_results.json, sim_descent.png
python3 slice_all.py out/ <PrusaResearch.ini> sliced/   # eine Platte, MK4S 0.6 / MK4S HF0.4 / MK4 0.6
```

`slice_all.py` wurde mit PrusaSlicer 2.7.2 und den Profilen 2.5.16 aus `prusa3d/PrusaSlicer-settings-prusa-fff` benutzt
(zwei Variablen im Start-G-Code werden ersetzt, weil 2.7.2 sie nicht kennt). G-Code liegt nicht im Repo.

## Simulation (Annahmen: 200 g, Auslösung in 2000 m, Potenz-Windprofil, Cd 0,75 / 0,60)

![Simulation](sim_descent.png)

| | 5 m/s Bodenwind | 10 m/s Bodenwind |
|---|---|---|
| Hauptschirm sofort offen | 3786 m Abdrift | 7572 m |
| Bremsschirm 17 cm (15 m/s), Hauptschirm 47 cm ab 70 m | 1329 m | 2658 m |

Landung mit etwa 5 m/s senkrecht. Versagt der Hauptschirm, sind es 15 m/s (22 J).
Die Abdrift hängt praktisch nur von der Zeit in der Luft ab, nicht von der Schirmform.
