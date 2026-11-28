#!/usr/bin/env python3
"""Nominal desktop enclosure layout check; not a flight/drop simulation.

All dimensions are millimeters, mass is grams. Replace measured hardware values
before approving a print. This checks geometry and desk sliding, not structural
strength, impact safety, or radio performance.
"""

import json

WALL = 2.5
FLOOR = 3.0
INSIDE = (130.0, 72.0, 55.0)
OUTSIDE = (135.0, 77.0, 60.0)
TRAY = 2.5
PCB_KEEPOUT = 22.0

# Replace with measurements of the actual parts, not listing photos.
BANK = (100.0, 56.0, 28.0)
PLUG_CORRIDOR = (20.0, 56.0, 28.0)  # beyond the bank along x, for cable/plug
STRAP_ALLOWANCE = 1.0
ESP32 = (60.0, 32.0)
CC1101 = (42.0, 26.0)
CABLE_AISLE = 8.0
ESP32_CONNECTOR_CORRIDOR = (20.0, 32.0)  # at the board's USB end


def contains(outer, inner):
    return all(o >= i for o, i in zip(outer, inner))


def check_layout():
    results = {}
    # Full usable height below the nominal board keep-out; tray supports are a
    # CAD feature and must be checked against the actual bank and plug.
    available_power_height = INSIDE[2] - TRAY - PCB_KEEPOUT
    required_bay_height = BANK[2] + STRAP_ALLOWANCE
    available_height = available_power_height - required_bay_height
    results["power_bay_nominal_fit"] = contains((INSIDE[0], INSIDE[1], available_power_height), BANK)
    results["strap_plus_tray_height_ok"] = available_height >= 0
    results["height_remaining_mm"] = round(available_height, 1)
    results["power_bay_nominal_unused_volume_cm3"] = round(
        (INSIDE[0] * INSIDE[1] * available_power_height
         - BANK[0] * BANK[1] * BANK[2]) / 1000, 1)

    # Conservative side-by-side placement, including a separate plug corridor.
    power_footprint = (BANK[0] + PLUG_CORRIDOR[0], max(BANK[1], PLUG_CORRIDOR[1]))
    power_height = max(BANK[2], PLUG_CORRIDOR[2]) + STRAP_ALLOWANCE
    results["bank_and_plug_fit_width"] = contains((INSIDE[0], INSIDE[1]), power_footprint)
    results["bank_and_plug_x_mm"] = power_footprint[0]
    results["bank_and_plug_y_mm"] = power_footprint[1]
    results["bank_and_plug_z_mm"] = power_height
    results["bank_and_plug_nominal_fit"] = results["bank_and_plug_fit_width"] and results["strap_plus_tray_height_ok"]

    # ESP32 and radio plus the USB-plug keep-out must all fit on the deck.
    required_deck_x = ESP32_CONNECTOR_CORRIDOR[0] + ESP32[0] + CABLE_AISLE + CC1101[0]
    results["required_deck_x_mm"] = required_deck_x
    results["required_deck_y_mm"] = max(ESP32[1], CC1101[1])
    results["deck_fit"] = contains(INSIDE[:2], (required_deck_x, results["required_deck_y_mm"]))
    results["available_below_pcb_keepout_mm"] = INSIDE[2] - TRAY - PCB_KEEPOUT
    return results


def desk_slide_estimate():
    # A conservative 0.3 friction coefficient and a deliberately gentle 1 N
    # thumb press: not a measured test, just a target for the physical check.
    friction_coefficient = 0.3
    lateral_force_n = 1.0
    required_mass_kg = lateral_force_n / (friction_coefficient * 9.81)
    return {
        "friction_coefficient_assumption": friction_coefficient,
        "lateral_force_assumption_n": lateral_force_n,
        "estimated_mass_to_resist_slide_g": round(required_mass_kg * 1000, 1),
        "note": "Replace with measured rubber-feet friction and button force; this is not a certification.",
    }


def print_mass_estimate():
    # Bounding-box estimate, before the actual hollow lid/tray are modeled.
    # Jan must replace this with the slicer estimate and then a scale reading.
    outer_x, outer_y, outer_z = OUTSIDE
    inner_x, inner_y, inner_z = INSIDE
    wall_volume_mm3 = (
        outer_x * outer_y * FLOOR
        + 2 * (outer_x + outer_y - 2 * WALL) * WALL * (outer_z - FLOOR)
        + inner_x * inner_y * TRAY
    )
    pla_density_g_cm3 = 1.24
    shell_mass_g = wall_volume_mm3 / 1000 * pla_density_g_cm3
    # No measured electronics masses are available yet; these are placeholders
    # for weighing, not product claims or a flight weight budget.
    return {
        "pla_density_assumption_g_cm3": pla_density_g_cm3,
        "nominal_shell_tray_mass_estimate_g": round(shell_mass_g, 1),
        "electronics_mass_status": "measure actual ESP32, CC1101, antenna, wiring and power bank",
        "mass_feedback_rule": "replace estimates with slicer output and measured assembled mass; keep a 20 percent design reserve for fit changes",
        "note": "This is a tabletop enclosure estimate, not a flight or drop-system mass budget.",
    }


def main():
    results = check_layout()
    results["desk_slide_estimate"] = desk_slide_estimate()
    results["print_mass_estimate"] = print_mass_estimate()
    print(json.dumps(results, indent=2, ensure_ascii=True))
    failed = [name for name in ("power_bay_nominal_fit", "strap_plus_tray_height_ok",
                                "bank_and_plug_nominal_fit", "deck_fit") if not results[name]]
    if failed:
        raise SystemExit("Nominal layout failed: " + ", ".join(failed))
    print("Nominal layout passes. Measure the actual boards, plug bodies, bank, straps and print tolerances before approval.")


if __name__ == "__main__":
    main()
