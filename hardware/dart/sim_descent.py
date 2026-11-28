#!/usr/bin/env python3
"""
Sinkflug-Simulation Dart: Abdrift durch Seitenwind, Landegeschwindigkeit, Oeffnungsstoss.

Modell (2D, Punktmasse): Luftwiderstand entgegen der Anstroemung, Luftdichte nimmt mit der
Hoehe ab, Wind nimmt mit der Hoehe zu (Potenzprofil). Zwei Stufen: Bremsschirm ab Ausloesung,
Hauptschirm ab einer Ausloesehoehe. Der Hauptschirm fuellt sich ueber eine Strecke von
FILL_N Schirmdurchmessern.

Das ist eine Abschaetzung, kein Ersatz fuer einen Falltest: Cd-Werte, Fuellstrecke und
Windprofil sind Annahmen (siehe Konstanten).
"""
import json
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

G = 9.81
RHO0, H_SCALE = 1.225, 8500.0
MASS = 0.20            # kg, Dart komplett mit Elektronik und Schirmen (Schaetzung, nachwiegen)
H0 = 2000.0            # m Ausloesehoehe
WIND_EXP = 0.16        # Potenzprofil, offenes Gelaende
CD_MAIN, CD_DROGUE = 0.75, 0.60
CDA_BODY = 0.0006      # Rumpf allein
FILL_N = 8.0           # Fuellstrecke Hauptschirm in Schirmdurchmessern
SERVO_DELAY = 0.25     # s
ALT_ERR = 30.0         # m Fehler der Hoehenmessung (GPS/Baro + Gelaende am Landeort)


def rho(z):
    return RHO0 * np.exp(-max(z, 0.0) / H_SCALE)


def wind(z, u10):
    return u10 * (max(z, 1.0) / 10.0) ** WIND_EXP


def cda_for(v_term):
    return 2 * MASS * G / (RHO0 * v_term ** 2)


def simulate(v_drogue, v_main, h_main, u10, dt=0.01, drogue=True, main=True):
    """v_drogue / v_main: Sinkgeschwindigkeit der Stufe auf Meereshoehe. h_main: wahre Ausloesehoehe."""
    cda_d = cda_for(v_drogue) if drogue else CDA_BODY
    cda_m = cda_for(v_main)
    d_main = np.sqrt(4 * (cda_m / CD_MAIN) / np.pi)
    x, z, vx, vz, t = 0.0, H0, wind(H0, u10), 0.0, 0.0
    t_trig, fill, s_fill = None, 0.0, 0.0
    peak_g, z_settled = 0.0, None
    xs, zs = [x], [z]
    while z > 0 and t < 3600:
        cda = min(cda_d, CDA_BODY + (cda_d - CDA_BODY) * t / 1.0)      # Bremsschirm steht nach 1 s
        if main and t_trig is None and z <= h_main:
            t_trig = t
        if main and t_trig is not None and t >= t_trig + SERVO_DELAY:
            s_fill += np.hypot(vx - wind(z, u10), vz) * dt
            fill = min(1.0, s_fill / (FILL_N * d_main))
            cda = cda_d + (cda_m - cda_d) * fill ** 2                    # Flaeche waechst quadratisch
            if z_settled is None and fill >= 1.0 and abs(vz) < 1.1 * v_main:
                z_settled = z
        rx, rz = vx - wind(z, u10), vz
        vr = np.hypot(rx, rz)
        f = 0.5 * rho(z) * cda * vr
        ax, az = -f * rx / MASS, -G - f * rz / MASS
        if t_trig is not None:
            peak_g = max(peak_g, np.hypot(ax, az + G) / G)
        vx += ax * dt; vz += az * dt; x += vx * dt; z += vz * dt; t += dt
        xs.append(x); zs.append(z)
    return dict(drift=x, time=t, v_vert=-vz, v_horiz=vx, peak_g=peak_g,
                h_used=(h_main - z_settled) if z_settled is not None else None,
                d_main=d_main, d_drogue=np.sqrt(4 * (cda_d / CD_DROGUE) / np.pi), xs=np.array(xs), zs=np.array(zs))


def optimise(u10, v_land_max=5.0, g_max=15.0, e_fail_max=25.0, settle_floor=20.0):
    """Kleinste Abdrift unter Nebenbedingungen. e_fail_max: Aufprallenergie, falls der Hauptschirm NICHT oeffnet."""
    best, rows = None, []
    for v_d in np.arange(6.0, 30.1, 1.0):
        e_fail = 0.5 * MASS * v_d ** 2
        for v_m in (4.0, 4.5, 5.0):
            for h in np.arange(40.0, 301.0, 10.0):
                # schlechtester Fall: Hoehenmesser liest ALT_ERR zu hoch -> wahre Hoehe ist niedriger
                worst = simulate(v_d, v_m, h - ALT_ERR, u10, dt=0.02)
                ok = (worst["h_used"] is not None and (h - ALT_ERR) - worst["h_used"] >= settle_floor
                      and worst["v_vert"] <= v_land_max and worst["peak_g"] <= g_max and e_fail <= e_fail_max)
                if not ok:
                    continue
                nom = simulate(v_d, v_m, h, u10, dt=0.02)
                rows.append((v_d, v_m, h, nom["drift"], nom["peak_g"], e_fail))
                if best is None or nom["drift"] < best[3]:
                    best = rows[-1]
                break                                   # kleinste zulaessige Hoehe fuer dieses Paar reicht
    return best, rows


def main(out="."):
    res = {}
    for u10 in (5.0, 10.0):
        best, _ = optimise(u10)
        v_d, v_m, h, *_ = best
        nom = simulate(v_d, v_m, h, u10)
        only_main = simulate(v_d, v_m, H0, u10, drogue=False)           # Hauptschirm sofort
        res[f"wind_{u10:.0f}"] = dict(
            v_drogue=v_d, v_main=v_m, h_main=h, drift_m=round(nom["drift"]), time_s=round(nom["time"]),
            v_land_vert=round(nom["v_vert"], 1), v_land_horiz=round(nom["v_horiz"], 1), peak_g=round(nom["peak_g"], 1),
            h_used_m=round(nom["h_used"], 1), d_main_cm=round(nom["d_main"] * 100), d_drogue_cm=round(nom["d_drogue"] * 100),
            fail_energy_J=round(0.5 * MASS * v_d ** 2, 1),
            drift_main_only_m=round(only_main["drift"]), time_main_only_s=round(only_main["time"]))
    # Trade-off bei 5 m/s Wind: Bremsschirm-Geschwindigkeit variieren
    sweep = []
    for v_d in (6, 8, 10, 12, 14, 16, 20, 25, 30):
        r = simulate(float(v_d), 4.5, 100.0, 5.0, dt=0.02)
        sweep.append(dict(v_drogue=v_d, drift_m=round(r["drift"]), peak_g=round(r["peak_g"], 1),
                          fail_energy_J=round(0.5 * MASS * v_d ** 2, 1), d_drogue_cm=round(r["d_drogue"] * 100)))
    res["sweep_wind5_main4.5_h100"] = sweep
    free = simulate(1.0, 4.5, 100.0, 5.0, drogue=False, dt=0.005)
    res["ohne_bremsschirm"] = dict(v_vor_oeffnung=round(float(np.max(np.abs(np.diff(free["zs"]))) / 0.005), 0),
                                   peak_g=round(free["peak_g"]), drift_m=round(free["drift"]))
    print(json.dumps(res, indent=1))
    json.dump(res, open(f"{out}/sim_results.json", "w"), indent=1)

    # ---------------------------------------------------------------- Grafik
    ink, sub, grid, blue, orange, aqua = "#191919", "#666666", "#e6e6e6", "#257de0", "#f47230", "#00b894"
    b5 = res["wind_5"]
    fig, axs = plt.subplots(1, 4, figsize=(15, 4.3), facecolor="white", gridspec_kw={"width_ratios": [1.5, 1, 1, 1]})
    ax = axs[0]
    cases = [("Hauptschirm sofort", simulate(b5["v_drogue"], b5["v_main"], H0, 5.0, drogue=False, dt=0.05), orange),
             ("Bremsschirm, dann Hauptschirm", simulate(b5["v_drogue"], b5["v_main"], b5["h_main"], 5.0, dt=0.05), blue)]
    for name, r, c in cases:
        ax.plot(r["xs"], r["zs"], color=c, lw=2, label=name)
        ax.annotate(f"{r['drift']:.0f} m", (r["xs"][-1], 0), xytext=(0, 8), textcoords="offset points",
                    ha="center", color=ink, fontsize=9)
    ax.set_title("Flugbahn bei 5 m/s Bodenwind", loc="left", color=ink, fontsize=11)
    ax.set_xlabel("Abdrift (m)", color=sub); ax.set_ylabel("Höhe (m)", color=sub)
    ax.legend(frameon=False, fontsize=9, labelcolor=ink, loc="upper right")
    xs = [s["v_drogue"] for s in sweep]
    for ax, key, title, unit in ((axs[1], "drift_m", "Abdrift", "m"), (axs[2], "peak_g", "Öffnungsstoß Hauptschirm", "g"),
                                 (axs[3], "fail_energy_J", "Aufprall, falls Hauptschirm versagt", "J")):
        ys = [s[key] for s in sweep]
        ax.plot(xs, ys, color=blue, lw=2, marker="o", ms=4)
        ax.axvline(b5["v_drogue"], color=sub, lw=1, ls=(0, (3, 3)))
        ax.set_title(f"{title} ({unit})", loc="left", color=ink, fontsize=11)
        ax.set_xlabel("Sinkrate am Bremsschirm (m/s)", color=sub)
    axs[1].annotate("gewählt", (b5["v_drogue"], axs[1].get_ylim()[1]), xytext=(4, -12), textcoords="offset points",
                    color=sub, fontsize=9)
    for ax in axs:
        ax.grid(color=grid, lw=0.8); ax.set_axisbelow(True); ax.tick_params(colors=sub, labelsize=9)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(grid)
        ax.set_ylim(bottom=0)
    fig.tight_layout()
    fig.savefig(f"{out}/sim_descent.png", dpi=130)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
