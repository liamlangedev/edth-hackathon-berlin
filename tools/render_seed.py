#!/usr/bin/env python3
"""Studio renders of the SEED CAD models.

Usage:
    python3 -m venv .venv && .venv/bin/pip install trimesh pyrender "PyOpenGL<3.2"
    .venv/bin/python render_seed.py --cad <repo>/cad --out <repo>/demo/renders

Models (from feature/drop-design-v3):
    cad/modelle_gesamt/Komplettsystem_zusammengebaut.glb   rig + base station
    cad/base_station/stl/Base_Station_explodiert.glb       base station parts
    cad/dart_v8/stl/*.stl                                  dart parts
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import trimesh

from render_cad import load_glb, load_stl_parts, render, rx

BASE_COLORS = {
    "01": "#c8742c", "02": "#dedbd2", "03": "#3a3d42", "04": "#dedbd2", "05": "#c8742c",
    "06": "#c8742c", "07": "#7c8264", "08": "#3a3d42", "11": "#dedbd2",
    "ref_servo": "#2e6fb7", "ref_esp32": "#3c3489", "ref_cc1101": "#185fa5",
    "ref_elko": "#1d1d1d", "ref_fallschirm": "#e8d9b8", "ref_auswurf": "#8a8a86",
    "ref_antenne": "#2c2c2a", "ref_ballast": "#4a4a46", "ref_ky038": "#0f6e56",
    "ref_ky009": "#d4537e",
}
DART_PARTS = [
    "01_nase_mit_stange", "02_elektronik_bucht", "03_elektronik_schlitten", "04_heck_finnen_kern",
    "05_sicherungskeil_ausloeseservo", "06_ausloese_scheibe", "07_schirmhaube",
    "08_ballon_kupplung", "ref_servo_R", "ref_esp32", "ref_cc1101_433mhz", "ref_elko_4700uF",
    "ref_fallschirm_paket", "ref_auswurffeder", "ref_ballast", "ref_ky038_big_sound",
    "ref_ky009_rgb_led",
]


def color_of(name, palette):
    for key, value in palette.items():
        if name.startswith(key):
            c = value.lstrip("#")
            return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return (0.78, 0.77, 0.74)


def base_station(cad):
    """Assembled base station: lid closed, holder at the back, antenna stub, mast in front."""
    items = load_glb(os.path.join(cad, "base_station/stl/Base_Station_explodiert.glb"), transform=rx(90, "x"))
    out = []
    for name, m, c in items:
        if name.startswith("ref_antenne"):
            continue                       # retracted: replaced by a short SMA stub
        if name.startswith("base_02_frontdeckel"):
            m.apply_translation((0, 69.2, 0))
        if name.startswith("base_03_halter"):
            m.apply_translation((0, -60, 0))
        out.append((name, m, c))
    stub = trimesh.creation.cylinder(radius=3.4, height=46, sections=24)
    stub.apply_translation((43, -18, 126 + 23))
    out.append(("ref_antenne_stub", stub, (0.16, 0.16, 0.17)))
    pole = trimesh.creation.cylinder(radius=12, height=150, sections=36)
    pole.apply_translation((35, 300, 60))
    out.append(("mast", pole, (0.26, 0.28, 0.29)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cad", required=True, help="path to the cad/ folder of feature/drop-design-v3")
    ap.add_argument("--out", default="demo/renders")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    cad = args.cad

    # 1) system: 4-box rig + base station
    items = load_glb(os.path.join(cad, "modelle_gesamt/Komplettsystem_zusammengebaut.glb"), transform=rx(90, "x"))
    for name, m, _ in items:
        if name.startswith("BaseStation"):
            m.apply_translation((-60, 0, 0))
    render(items, os.path.join(args.out, "system.png"), az=-50, el=22, margin=1.12, fov=30,
           W=2400, H=1500, reflect=0.20, glow=(0.10, 0.22, 0.16))

    # 2) 4-box drop rig
    rig = [(n, m, c) for n, m, c in items if not n.startswith("BaseStation")]
    render(rig, os.path.join(args.out, "rig.png"), az=-38, el=40, margin=1.0, fov=28,
           W=2000, H=1250, reflect=0.12, glow=(0.06, 0.16, 0.12))

    # 3) base station
    render(base_station(cad), os.path.join(args.out, "base.png"), az=-56, el=13, margin=1.0, fov=26,
           W=1200, H=1500, reflect=0.10, glow=(0.07, 0.17, 0.12))

    # 4) dart
    parts = load_stl_parts([os.path.join(cad, "dart_v8/stl", n + ".stl") for n in DART_PARTS],
                           rx(90, "x") @ rx(90, "y"), lambda n: color_of(n, BASE_COLORS))
    render(parts, os.path.join(args.out, "dart.png"), az=-45, el=26, margin=1.0, fov=28,
           W=2400, H=1200, reflect=0.09, glow=(0.07, 0.16, 0.12))


if __name__ == "__main__":
    main()
