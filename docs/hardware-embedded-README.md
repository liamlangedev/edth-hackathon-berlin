# Hardware and embedded developer — start here

Updated 28 November 2026.

Your next deliverable is a battery-powered sensor prototype with a common interface for adding supported modules. A second team member should be able to start the devices and identify their actual readings at the receiver. The platform developer will handle the laptop application and its data processing.

## Documented bench baselines

For the newer base station on `main` (PR #5), see the [base station handover](basisstation-fusion.md). The older direct-link sketch is described below; its counter semantics do not automatically apply to PR #5.

The team confirms that the latest commit on `hardware/cc1101-433mhz`, reviewed at `c8d4a03`, runs on the devices. It contains an ESP8266 transmitter, an ESP32 receiver, wiring references and a startup guide. Its README reports a tabletop result of 50 received packets out of 50. That is the existing team's reported result.

[Working firmware and instructions](https://github.com/janburhoffAI/edth-hackathon-berlin/tree/c8d4a03418dca89f3bf3198c96e48a28a0bf0940/hardware/cc1101_433mhz). If the physical kit differs, [verify roles, device IDs and the receiver counters at the bench](hardware-basis-recherche.md). The documented receiver's `lost` counter must not be used as a per-source result with two senders.

The receiver prints text over USB serial at **115200 baud**. The existing transmitter sends these fields:

| Field | Current meaning |
|---|---|
| `nodeId` | Original sender identity |
| `messageType` | Message type in the existing packet |
| `counter` | 16-bit message counter |
| `value` | Sender uptime in seconds, stored in 16 bits |

The receiver also prints RSSI, LQI and its local receive, loss and CRC-error counters. The firmware source already describes these fields. The platform developer can read that source and adapt the existing text output.

The existing message has no source boot identifier or UTC generation timestamp. The software needs to preserve that uncertainty when interpreting resets, duplicates and data age. The reviewed sketches implement a direct sender-to-receiver link. Their README lists forwarding as future work. Report any newer implementation by its actual commit and demonstrated behavior.

## What has changed in the project

- **Each node should have its own battery.** Battery type, available capacity and actual number of completed devices still need to be established from the parts on hand.
- **Real modular sensors are now a shared requirement.** The first reported kit modules are labelled **“Big Sound”** and **flame**. Their exact models and outputs still need inspection.
- **The receiver and dashboard should understand sensor descriptions.** A module has an instance identity, supported channels, value types, units where established, and status information.
- **The laptop application already has a starting implementation.** `python3 src/server.py` starts it at `http://localhost:8765`. It includes USB line capture, storage, station/sensor views, a reported-link diagram, export/replay and work items. Integration with your actual sensor output remains to be completed.
- **The software plan now includes expected inventory and acceptance criteria.** The platform will track which stations and channels were expected, which have usable data, and which information remains unknown.

“Big Sound” is a product label. Start by identifying the output the actual module provides. A numeric raw value or a threshold event needs its own description. A calibrated value in decibels requires an appropriate measurement basis. The flame module likewise needs its real output described. CO₂ sensing remains an idea until a suitable physical sensor is identified.

## Your tasks, in order

### 1. Identify the parts and finish independent power

- [ ] List the actual boards and sensor modules available. Record module markings and available outputs.
- [ ] Give each completed station a visible identity matching its transmitted identity.
- [ ] Complete a suitable battery supply for each intended station using the actual component requirements.
- [ ] Check startup and continued operation when the device is powered by its intended battery.
- [ ] Record the battery type and observed operating duration. Keep measured duration and any longer estimate distinguishable.

**Done when** another team member can identify and start each completed station on its own supply. Record the actual number of completed stations.

### 2. Implement the first real sensor

- [ ] Start with one available kit module and establish what its output means.
- [ ] Keep module initialization, reading and status handling behind a small common driver interface.
- [ ] Keep the module's board configuration explicit. Analog or digital modules may require configured profiles. Automatic detection needs its own verified support.
- [ ] Report the actual reading together with station, module instance and channel identity.
- [ ] Give a raw value a documented meaning. Give a physical unit only where the sensor and conversion support it.
- [ ] Record the result of a safe, ordinary bench stimulus appropriate to the module.

**Done when** a person can identify the physical sensor and find the corresponding real value or threshold state in the receiver output.

### 3. Add a second supported module through the same interface

- [ ] Add the other available module using its own driver and profile.
- [ ] Allow different instances of the same module type to have different identities.
- [ ] Keep existing channels identifiable when another module is added.
- [ ] Agree with the platform developer how partial readings and temporarily unavailable channels are represented.

**Done when** the platform can display both supported modules through the common description. Further supported modules should follow the same driver/profile pattern.

### 4. Agree on capability descriptions with the platform developer

The common description needs the following information:

| Description | Meaning |
|---|---|
| Station and module instance | Which device and which attached module produced the data |
| Profile identity and revision | Which interpretation of that module's outputs applies |
| Channel identity | Which measurement or threshold state this value represents |
| Value type | Numeric raw value, numeric physical measurement, or boolean threshold state |
| Unit and meaning | Established physical unit or explicitly described raw/threshold output |
| Supported status information | What the driver can actually determine about initialization and reading failures |
| Available time information | Known source time, uptime, or explicitly unknown source time |

- [ ] Agree on a versioned description and the mapping from your actual output.
- [ ] Give the gateway and platform enough information to associate readings with the correct profile revision.
- [ ] A description file tied to the firmware configuration can be the first integration path. A later transmitted description should express the same information.
- [ ] Mark unsupported or unknown information explicitly.
- [ ] Send the platform developer a sample whenever the output format changes.

The local platform accepts the original `schemaVersion: 1` as well as [`schemaVersion: 2`](local-platform.md#datenvertrag-ereignis), which supports capability descriptions, physical measurements, raw numeric readings and boolean states. This is the **local capture format**, not the current six-byte radio message. The documented CC1101 receiver text already parses as uptime and receiver diagnostics, with the original line preserved. A real sensor's output still needs to be checked before claiming a sensor capture.

### 5. Make device states understandable

- [ ] Observe startup, source restart and receiver restart using the actual devices.
- [ ] Establish which sensor failures the chosen driver can detect. For other situations, report an unknown status.
- [ ] Keep a valid zero reading distinguishable from a failed read.
- [ ] Check whether the real hardware can determine disconnection before reporting “disconnected”.
- [ ] Document how identity, counter and uptime behave after a restart.
- [ ] Record a normal phase, a source pause and a resumption of readings for the joint software check.

**Done when** the receiver output and its description let the platform distinguish valid readings, documented errors and unknown states.

### 6. Run the device long enough for the agreed demonstration

- [ ] Agree on the needed demonstration duration with the team.
- [ ] Record the start and end of an actual battery-powered run and any observed interruption.
- [ ] Include the firmware commit, station identity, battery and attached module in the run notes.
- [ ] Report a shortened or interrupted run with its actual duration and known outcome.

**Done when** the team knows the observed runtime and which stations can support the next planned sensor demonstration.

### 7. Hand over a reproducible prototype

- [ ] Push the demonstrated firmware commit on your working branch.
- [ ] Record exact library and board-package versions used for that build.
- [ ] Write a short startup guide with normal output, recognizable error states and shutdown.
- [ ] Have another team member start the prototype from the guide and record any help they needed.
- [ ] Join the platform developer for one actual sensor capture when both sides are available.

**Done when** another team member can start the devices and the platform can preserve a real sensor run with enough context to understand it later.

## What the platform developer owns

| Your embedded work | Platform work |
|---|---|
| Read the actual attached modules | Parse your documented output and preserve original lines |
| Describe module instances and outputs | Store profiles, versions and per-channel history |
| Report device facts and detectable errors | Show known, stale, failed and unknown states with evidence |
| Provide actual identifiers and available time fields | Handle duplicates, resets and uncertainty using the available information |
| Maintain device startup and battery operation | Maintain the laptop application and capture status |
| Identify supported sensor capabilities | Generate standard sensor views from those descriptions |
| Provide a working prototype and build reference | Add inventory, geographic observations, diagnostic hints and replay |

For a new sensor, agree on its description and output. The platform's standard display should follow from that profile. If another node needs to interpret these capabilities, document that use case before making metadata distribution a requirement for every node.

## Minimal handover package

The package consists of a firmware commit, a short start guide, the actual device/sensor/battery inventory, a capability description for the supported modules, and a short real receiver log. Record completed and still-open checks.

A receiver log means copied or saved serial output. The platform developer can save it during integration if the receiver is accessible. Existing working firmware and documented text output are enough to begin the software work now.

The detailed shared interface is in [hardware-software-handoff.md](hardware-software-handoff.md). Claude's application work is in [claude-implementation-handoff.md](claude-implementation-handoff.md).
