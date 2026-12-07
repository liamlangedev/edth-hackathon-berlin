# Demo-Material

Alle Screenshots in [`screenshots/`](screenshots/) stammen aus der **Operator-Ansicht**
(`src/dashboard/`) und zeigen **simulierte** Daten aus `sim.js` – keinen Live-Mitschnitt.
Aufgenommen am 29. November 2026 auf `feature/dashboard-ui`.

## Übersicht

| Bild | Was zu sehen ist |
|---|---|
| [`default.png`](screenshots/default.png) | Standardansicht: Karte mit MGRS-Gitter, Einheiten, Abdeckung und Alarmen |
| [`night.png`](screenshots/night.png) | Nachtmodus mit reduzierter Helligkeit; Rot/Gelb behalten ihre Bedeutung |
| [`silence.png`](screenshots/silence.png) | Stille Einheit bzw. ausgefallene Verbindung |

<p align="center">
  <img src="screenshots/default.png" alt="Standardansicht" width="49%">
  <img src="screenshots/night.png" alt="Nachtmodus" width="49%">
</p>

## Abdeckung, Alarme und Ausfälle

| Bild | Was zu sehen ist |
|---|---|
| [`jammer-alarms.png`](screenshots/jammer-alarms.png) | Alarmstapel bei angenommenem Jamming |
| [`alarm-click.png`](screenshots/alarm-click.png) | Alarm geöffnet, mit Beleg und Prüfschritt |
| [`fail-B2.png`](screenshots/fail-B2.png) | Ausfall der Relaisstation B-2 |
| [`fail-B2-unacked.png`](screenshots/fail-B2-unacked.png) | Ausfall erkannt, noch nicht quittiert |
| [`fail-B2-acked.png`](screenshots/fail-B2-acked.png) | Ausfall quittiert, Abdeckungsverlust bleibt sichtbar |
| [`fail-B2-restored.png`](screenshots/fail-B2-restored.png) | Station wieder da, Abdeckung wiederhergestellt |
| [`fail-B2-1920.png`](screenshots/fail-B2-1920.png) | Dieselbe Lage in 1920 px Breite |

## Deploy-Orders

| Bild | Was zu sehen ist |
|---|---|
| [`deploy.png`](screenshots/deploy.png) | Deploy-Dialog mit Einheitenauswahl und Ziel |
| [`deploy-suggest.png`](screenshots/deploy-suggest.png) | Vorschlag für die nächste Einheit |
| [`deploy-chain.png`](screenshots/deploy-chain.png) | Kette aus mehreren Orders |
| [`deploy-chain-1.png`](screenshots/deploy-chain-1.png), [`deploy-chain-3.png`](screenshots/deploy-chain-3.png) | Zwischenstände der Kette |
| [`unit-menu.png`](screenshots/unit-menu.png) | Kontextmenü einer Einheit |

## Gebiet (AO) und Cluster

| Bild | Was zu sehen ist |
|---|---|
| [`ao-edit-handles.png`](screenshots/ao-edit-handles.png) | AO bearbeiten: Eckpunkte ziehen |
| [`ao-edit-inserted.png`](screenshots/ao-edit-inserted.png) | AO bearbeiten: Punkt eingefügt |
| [`ao-edit-invalid.png`](screenshots/ao-edit-invalid.png) | AO bearbeiten: ungültige Eingabe |
| [`cluster.png`](screenshots/cluster.png) | Cluster mehrerer Einheiten |
| [`cluster-fanned.png`](screenshots/cluster-fanned.png) | Cluster aufgefächert |
| [`cluster-selected.png`](screenshots/cluster-selected.png) | Einheit im Cluster ausgewählt |

## SAPIENT-Bridge

| Bild | Was zu sehen ist |
|---|---|
| [`sapient-menu.png`](screenshots/sapient-menu.png) | SAPIENT-Menü |
| [`sapient-up.png`](screenshots/sapient-up.png) | Bridge verbunden, Statusmeldungen |
| [`sapient-task-suggestion.png`](screenshots/sapient-task-suggestion.png) | Vom System vorgeschlagene Aufgabe |

Die Bridge liegt in [`src/dashboard/bridge/`](../src/dashboard/bridge/) und spricht
SAPIENT (BSI Flex 335) sowie CoT für TAK.

## CAD-Renders

Die Renders stammen aus `feature/drop-design-v3`; die vollständigen CAD-Dateien
(STL, STEP, G-code, Aero-Simulation) liegen nur dort.

| Bild | Was zu sehen ist |
|---|---|
| [`cad/system-rig-und-basis.png`](cad/system-rig-und-basis.png) | Komplettsystem: 4er-Rig mit vier Sensorboxen und Basisstation |
| [`cad/abwurf-rig-4-boxen.png`](cad/abwurf-rig-4-boxen.png) | Abwurf-Rig für vier Boxen, zwei Servos |
| [`cad/basisstation-offen.png`](cad/basisstation-offen.png) | Basisstation-Gehäuse offen: TTGO ESP32, 18650, OLED, CC1101 |
| [`cad/dart-v8.png`](cad/dart-v8.png) | Dart v8, zusammengebaut |

<p align="center">
  <img src="cad/abwurf-rig-4-boxen.png" alt="Abwurf-Rig" width="49%">
  <img src="cad/dart-v8.png" alt="Dart v8" width="49%">
</p>

**Status:** gerendert und simuliert, nicht gedruckt und nicht geflogen.
