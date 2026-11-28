# CAD brief for Jan — tabletop relay enclosure

**Deliverable:** A printable, serviceable case for **one** ESP32 + CC1101 demo node. It should stand on its own, show the electronics when opened, and make the radio demo easy to reset or rewire. The tapered look is cosmetic. Balloons, parachute, and valve are presentation props only; the case stays on the table. No flight, release mechanism, pressurized parts, or drop testing.

## 1. Measure the real hardware first

Use the exact boards, antennas, cables, and power source from the bench kit. Record measurements in the CAD file before fixing any mounts or port cutouts:

| Part | What Jan needs from the electronics team |
|---|---|
| ESP32 dev board | L × W × H including headers, USB connector location and type, plug body with cable inserted, reset/boot button locations, mounting holes if present. |
| 433 MHz CC1101 module | L × W × H including headers, antenna connector or wire exit, mating connector size, and direction the antenna leaves the case. CC1101 is the chip name, not a board drawing. |
| USB power bank, if used | L × W × H, USB port location, connector and cable space, access to switch and charge LEDs. Use an intact off-the-shelf USB power bank; no bare cells or custom charging circuit in this enclosure. |
| Optional demo button / sensor | Exact button diameter, depth behind the panel, and retaining nut dimensions. No sensor-specific hole until the actual sensor is chosen; use a blank removable panel in v1. |

## 2. Start with this layout

All values below are **CAD starting values in mm**, not measurements of your boards. Model the boards and plugs as simple keep-out blocks. Keep the enclosure parametric so a measurement can change the model without redrawing it.

| Feature | v1 target / requirement |
|---|---|
| Main case | Approx. **135 × 77 × 60 outside**, excluding soft feet. Start with **130 × 72 × 55 clear inside** before tray hardware. Two parts: flat-bottom base and removable cover. If the power bank stays external, reduce the height after checking the plugs and wiring. |
| Electronics deck | Removable tray, approx. **2.5 mm thick**. Reserve **60 × 32 × 22** for the ESP32 and **42 × 26 × 22** for the CC1101, side by side, with a cable aisle between them. Keep USB/antenna ends toward accessible panels. Increase the reserved space if the measured headers or plug need it. |
| Power compartment | Reserve **100 × 56 × 28** under the tray as a starting envelope for a compact USB bank, **plus a separate opening/corridor for the plug and cable**. Use a removable hook-and-loop strap through two tray-side slots, not a friction fit against the battery. The nominal bay + tray + board keep-out already uses about **53 mm** of the **55 mm** internal height. Verify strap, tray supports, and lid clearance in the cutaway; if the power bank won't fit without pinching anything, use external USB power for v1. |
| PCB fit | Leave **1 mm clearance per side** as a starting value for printed retainers. Hold boards by free edges or actual mounting holes. Keep plastic clips and screws clear of components, solder joints, and header tails. Don't invent a bolt pattern from a listing photo. |
| Access panel | Put the ESP32 USB opening at a short end, where it can be reached without opening the lid. Size it for the **plug body**, not just the receptacle. Keep the other end accessible for the supplied antenna or its lead; smooth the edge where a wire passes. Optional button goes on a replaceable blank panel if the team supplies a part. |
| Print and fasteners | For an indoor prototype, use PLA with **2.5 mm nominal walls** and a **3 mm floor**. Print base and lid with flat faces on the bed, aiming for no supports. Use **two accessible M3 lid screws** into captive nuts; keep the fasteners away from boards and battery. Print a small fit coupon for the lid lip and a USB opening before printing the whole shell. |
| Table protection | Use **four stick-on rubber feet** on the flat underside, recessed only if needed. They stop sliding and soften an ordinary hand-set-down on a desk. No springs or impact-rated structure needed for the tabletop prototype. |

```text
TOP (cover off)
  USB access | ESP32  :  cable aisle  :  CC1101 | antenna access
              removable electronics tray
BELOW TRAY    optional strapped USB power bank, cable route at an end
UNDERSIDE     flat base with four rubber feet
```

**Visual features:** Give the cover a blunt taper with rounded edges. Reserve a flat **40 × 30 mm** exterior display patch for a fabric swatch labeled **PARACHUTE — MOCK** and a separate embossed **VALVE — MOCK** detail on the cover. The patch is display space, not a packed-parachute volume. Neither should be a functional compartment or have a release, servo linkage, or gas connection. If a button is installed, it is an electrical demo input only (changes the dashboard state). Display the party balloons on a separate stand next to the case; the balloons do not support the powered enclosure.

## 3. Mass and PLA print budget

Use the **same nominal space budget as above**; do not shrink the case before measuring the real boards, plugs, cable bend space and power bank. Jan prints in **PLA**. Use the slicer estimate for the actual hollow base, lid, tray and retainers, then weigh the finished parts on a scale.

| Mass item | Current budget / status |
|---|---|
| PLA base, cover, tray and retainers | Use the slicer estimate. The script's nominal shell/tray bounding estimate is only a starting check, not a finished-part mass. |
| ESP32, CC1101, antenna and wiring | **Measure and record individually.** No verified mass is available yet. |
| USB power bank | **Weigh the actual bank**, including its cable and retention strap. |
| Design reserve | Keep **20% reserve** on the printed enclosure mass until the first fit print; don't use that reserve to justify a different enclosure size. |
| Assembled node | Report measured total mass in grams and compare it with the desk-slide check. |

The mass budget is for **fit, print material and tabletop handling only**. It is not a payload, flight, parachute or landing specification. If the assembled node is too heavy or slides during the button test, Jan should report the measured cause and propose a larger base, different feet, or an external power bank rather than silently changing the electronics layout.

## 4. Calculations and desktop simulation

Run `python3 docs/mechanics-layout-check.py` from the repository root. It is a **nominal desktop layout calculator**, not a flight model. It checks whether the starting power-bank block, plug corridor, tray, boards and USB keep-out fit together. With the current starting values, the bank plus plug corridor needs **120 × 56 mm** in plan and **29 mm** in height including the strap allowance. The deck needs **130 mm** of width including a 20 mm USB-plug corridor, leaving only **1.5 mm** below the 22 mm board keep-out after tray and strap allowance. Treat these as warnings to check in CAD, not as a guaranteed fit.

For desk stability, the script gives a transparent estimate: at an assumed rubber/desk friction coefficient of **0.3**, a **1 N** sideways button press needs roughly **340 g** of supported mass to avoid sliding. That is only an estimate; weigh the assembled node, test it on the actual desk, and replace the assumption with measured behavior. Do not use this for impact or landing calculations.

Jan should iterate the CAD until the measured blocks and plug corridors have clearance, then perform a **desk acceptance simulation**: place the complete case on the demo table, press the button ten times from its normal access direction, open/close the lid twice, and inspect for board movement or trapped cables. A failed fit or moving board means change the geometry, not hide the problem with tape. Record the measured mass, actual fit results, and any changes to wall/tray dimensions.

The electronics team should compare the same short bench packet test with the enclosure open and closed. Report pass/fail and the test setup; this is not a range, ruggedness, jamming, or flight qualification. No 30 km drop dispersion, parachute landing, placement, or front-line mesh calculations are part of this branch.

## 5. CAD handoff and fit check

1. **Block out:** Put the measured hardware and fully inserted plugs into the CAD assembly. Share one top view and one cutaway in mm for an electronics-team fit review.
2. **Print for fit:** Print the lip/port coupon, then the base and cover. Make sure the actual USB cable can be plugged and unplugged with the lid closed and the antenna lead isn't pinched. Confirm the bank can be removed without dismounting either board.
3. **Accept on the bench:** The case sits flat and doesn't slide under a normal button press. Open and close it twice: boards and bank remain secured, no wires get trapped, and nothing can touch exposed board pins. With the intended power source and lid fitted, run the same bench radio check once with the case open and once closed; report any difference, don't claim range or ruggedness.
4. **Hand over:** Editable native/source CAD, STEP assembly, print files for both pieces (STL or 3MF), one dimensioned drawing or screenshot, the updated layout-check inputs/results, and a short list of hardware and fit changes. Record the exact board and power-bank variants that were checked.
