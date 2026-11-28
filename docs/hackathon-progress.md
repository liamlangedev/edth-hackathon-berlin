# Hackathon progress: link-loss bench demo

**Status:** Planning only. This note gives the team a demo to build and a problem hypothesis to take to mentors. No firmware, dashboard, or hardware results are recorded here yet.

## Problem and evidence

**Problem hypothesis:** When a primary communications path fails, a test operator needs to know whether fresh data are still arriving, whether an alternate path is carrying them, and when the display has only old data. The affected users, minimum useful data, and acceptable outage duration are not yet validated.

**Motivation, not proof of demand:** In October 2026, the [BBC reported](https://www.bbc.com/news/articles/cm2d6e62p49do) connectivity loss for affected moving Starlink terminals. Ukraine's [Ministry of Defence later reported restored Starlink/Starshield operation at higher speeds](https://mod.gov.ua/en/news/starlink-and-starshield-speed-restored-in-ukraine). This is a documented interruption, not a current or universal speed limit, and it does not establish which application mattered most. Losing an access path is not the same as losing every service: an application loses fresh data if no working path delivers them.

## Proposed solution and demo

The project idea is to separate the relay electronics from the carrier: the same bench node can be shown suspended or set on the desk. The demo tests the communications behavior, not the carrier. Use a local software transport as the primary test path; the alternate path can be emulated in software or use the optional bench radios below. The interruption should actually stop delivery on the selected path, rather than merely changing a UI label.

Display the status of a numbered test feed. Keep two indicators separate: **relay last heard** (when the receiver last saw a relay heartbeat) and **source data age** (how long ago the latest valid reading was generated, with the path that delivered it). A heartbeat is evidence that a relay was recently heard, not that the source is still delivering data. Silence means no recent reception, not proof that the device is powered off. An old or duplicate message must not make stale data appear live, even if it is the first copy the destination sees. Use a common clock for the test harness rather than comparing raw timestamps from independently booted microcontrollers.

Show a suspended mock node and a stationary desk node. Two party balloons and an optional inert enclosure are display props only. A button switches the dashboard from **suspended (simulated)** to **stationary (bench)**; it has no physical effect. A desk position can be measured and entered by hand. A moving icon should be marked simulated, or the display should say **position unknown**. If a previously measured position is shown, label it **last known** with its time. No localization is demonstrated. A [DWD radiosonde track](https://opendata.dwd.de/weather/weather_reports/radiosonde/trajectories/) can illustrate observed drift as a labeled replay; it does not predict the next flight or validate the network.

### Optional real radio bench test

Inventory reported by the team: three ESP32 boards and three nominal 433 MHz CC1101 modules. Confirm the exact board variants and matching supplied antennas before powering anything. Plan one pair each for test source, relay, and destination. Prefer ESP32 boards for their 3.3 V logic; classic Arduino Uno/Nano boards use 5 V logic, so do not connect their outputs directly to the CC1101. The two nRF24L01 modules in the kit use 2.4 GHz and cannot exchange packets with the 433 MHz modules. See the [TI CC1101 documentation](https://www.ti.com/product/CC1101). This is a planned tabletop forwarding test, not a radio selection for a future product.

### Demo pass/fail

Agree a freshness timeout before the run and keep it fixed. Record the relay and source indicators separately. Use actual test inputs to change reception, not buttons that paint the expected status.

| Action | Pass condition |
|---|---|
| Send numbered test messages on the primary test path; then block that path with no alternate active. | The destination first shows fresh data, then visibly marks the last value stale after the timeout. |
| Enable the alternate test path and deliver a buffered message older than the freshness limit that the destination has never seen. Then resume the source. | The buffered message does not clear the stale status. The destination returns to fresh only with a new, current message over the alternate path. For the radio bench test, count only messages confirmed as forwarded by the relay, not packets heard directly from the source. |
| Pause new source messages while relay heartbeats continue; then switch off the relay. | The source feed goes stale while the relay is still recently heard. Only after heartbeats stop and time out does the relay show **not recently heard**. |

Label both paths according to what ran. If both are simulated, report a test of the display and service-state logic only. If a CC1101 trial passes, report actual short-message forwarding in that bench setup, not an independent alternate uplink. The prototype does not demonstrate Starlink replacement, live video, flight, location tracking, or performance outside the bench.

## Mentor validation

1. In a bench-reproducible incident, did the test operator lose the primary path, a specific application, or just visibility into data freshness? What did they need to do next?
2. What is the smallest data feed that still helps, and how old can it get before the operator should stop relying on it?
3. Would knowing that data were stale or had resumed change an operator decision? If the only useful outcome was uninterrupted live video or the connection itself, narrow the claim: this demo would not solve that problem.
