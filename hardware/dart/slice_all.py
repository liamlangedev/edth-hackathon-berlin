#!/usr/bin/env python3
"""Druckplatten zusammenstellen und mit PrusaSlicer (CLI) fuer drei Drucker slicen.

Aufruf: python3 slice_all.py <stl_dir> <PrusaResearch.ini> <out_dir>
"""
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import trimesh

stl_dir, bundle, out_dir = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
out_dir.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- Profil-Bundle aufloesen
def parse(path):
    secs, cur = {}, None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\[(.+)\]\s*$", line)
        if m:
            cur = secs.setdefault(m.group(1), {})
        elif cur is not None and "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            cur[k.strip()] = v.strip()
    return secs


SECS = parse(bundle)


def resolve(kind, name):
    sec = SECS[f"{kind}:{name}"]
    merged = {}
    for parent in [p.strip() for p in sec.get("inherits", "").split(";") if p.strip()]:
        merged.update(resolve(kind, parent))
    merged.update(sec)
    return merged


DROP = {"inherits", "compatible_printers", "compatible_printers_condition", "compatible_prints",
        "compatible_prints_condition", "printer_variant", "default_print_profile",
        "default_filament_profile", "renamed_from"}


def write_config(path, printer, print_, filament, overrides):
    cfg = {}
    for kind, name in (("printer", printer), ("filament", filament), ("print", print_)):
        cfg.update(resolve(kind, name))
    cfg.update(overrides)
    # PrusaSlicer 2.7.2 kennt diese zwei Variablen der aktuellen Profile noch nicht:
    # im Start-G-Code durch ihre festen Werte aus dem Profil ersetzen.
    for var in ("filament_abrasive", "nozzle_high_flow"):
        val = cfg.get(var, "0").split(",")[0].split(";")[0].strip() or "0"
        for k in list(cfg):
            if k.endswith("_gcode"):
                cfg[k] = cfg[k].replace(f"{var}[0]", "true" if val == "1" else "false")
        print(f"   {var} = {val}")
    with open(path, "w", encoding="utf-8") as f:
        for k in sorted(cfg):
            if k not in DROP:
                f.write(f"{k} = {cfg[k]}\n")


# ---------------------------------------------------------------- Teile in Drucklage bringen
def oriented(name):
    m = trimesh.load(stl_dir / f"lite_{name}.stl")
    if name == "nose":                       # Nahtflaeche aufs Bett, Kuppe nach oben
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
    if name == "sled":                       # flach hinlegen
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    m.apply_translation([-m.bounds[:, 0].mean(), -m.bounds[:, 1].mean(), -m.bounds[0][2]])
    return m


def plate(names, gap=10.0, max_w=230.0):
    """Regal-Packung: Teile in Reihen bis max_w Breite, Reihen hintereinander."""
    rows, cur, w = [], [], 0.0
    for n in names:
        m = oriented(n)
        if n == "sled":                      # lange Seite entlang x
            m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1]))
            m.apply_translation([-m.bounds[:, 0].mean(), -m.bounds[:, 1].mean(), -m.bounds[0][2]])
        if cur and w + m.extents[0] > max_w:
            rows.append(cur); cur, w = [], 0.0
        cur.append(m); w += m.extents[0] + gap
    rows.append(cur)
    parts, y = [], 0.0
    for row in rows:
        depth, x = max(m.extents[1] for m in row), 0.0
        for m in row:
            m.apply_translation([x + m.extents[0] / 2, y + depth / 2, 0])
            x += m.extents[0] + gap
            parts.append(m)
        y += depth + gap
    p = trimesh.util.concatenate(parts)
    p.apply_translation([-p.bounds[:, 0].mean(), -p.bounds[:, 1].mean(), 0])
    assert p.extents[0] < 240 and p.extents[1] < 200 and p.extents[2] < 215, p.extents
    print("   Platte:", [round(float(e)) for e in p.extents], "mm")
    return p


ALL = ["tail", "mid", "nose", "sled", "ring", "ring", "sep"]
COMMON = {"perimeters": "2", "fill_density": "6%", "top_solid_layers": "3", "bottom_solid_layers": "3",
          "brim_width": "4", "support_material": "0"}
JOBS = [
    ("DART_alles_MK4S-06", ALL, "Original Prusa MK4S 0.6 nozzle", "0.32mm SPEED @MK4S 0.6", "Generic PLA @MK4S 0.6", COMMON),
    ("DART_alles_MK4S-HF04", ALL, "Original Prusa MK4S HF0.4 nozzle", "0.25mm SPEED @MK4S HF0.4", "Generic PLA @MK4S HF0.4", COMMON),
    ("DART_alles_MK4-06", ALL, "Original Prusa MK4 Input Shaper 0.6 nozzle", "0.32mm SPEED @MK4IS 0.6", "Generic PLA @PGIS 0.6", COMMON),
    # zwei Drucker gleichzeitig
    ("DART_1von2_MK4S-HF04_heck", ["tail", "sep"], "Original Prusa MK4S HF0.4 nozzle", "0.25mm SPEED @MK4S HF0.4",
     "Generic PLA @MK4S HF0.4", COMMON),
    ("DART_2von2_MK4S-06_rohr_nase_ringe_schlitten", ["mid", "nose", "sled", "ring", "ring"],
     "Original Prusa MK4S 0.6 nozzle", "0.32mm SPEED @MK4S 0.6", "Generic PLA @MK4S 0.6", COMMON),
]
JOBS += [
    # drei Drucker gleichzeitig
    ("DART_1von3_MK4S-HF04_heck", ["tail", "sep"], "Original Prusa MK4S HF0.4 nozzle", "0.25mm SPEED @MK4S HF0.4",
     "Generic PLA @MK4S HF0.4", COMMON),
    ("DART_2von3_MK4S-06_rohr", ["mid"], "Original Prusa MK4S 0.6 nozzle", "0.32mm SPEED @MK4S 0.6",
     "Generic PLA @MK4S 0.6", COMMON),
    ("DART_3von3_MK4-06_nase_ringe_schlitten", ["nose", "sled", "ring", "ring"],
     "Original Prusa MK4 Input Shaper 0.6 nozzle", "0.32mm SPEED @MK4IS 0.6", "Generic PLA @PGIS 0.6", COMMON),
]
if len(sys.argv) > 4:
    JOBS = [j for j in JOBS if sys.argv[4] in j[0]]

for fname, names, printer, print_, filament, extra in JOBS:
    stl = out_dir / f"{fname}.stl"
    plate(names).export(stl)
    ini = out_dir / f"{fname}.ini"
    write_config(ini, printer, print_, filament, extra)
    gcode = out_dir / f"{fname}.bgcode"
    r = subprocess.run(["prusa-slicer", "--load", str(ini), "--center", "125,105", "--export-gcode",
                        "--binary-gcode", "-o", str(gcode), str(stl)], capture_output=True, text=True, timeout=900)
    tail = (r.stdout + r.stderr).strip().splitlines()[-6:]
    print(f"== {fname}: exit {r.returncode}")
    print("\n".join("   " + t for t in tail))
