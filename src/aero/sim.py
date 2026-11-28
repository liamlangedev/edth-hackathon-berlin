import math
RHO, G, NU = 1.2, 9.81, 1.5e-5
M = 0.15          # kg, assumed total mass (flag: to be measured)
H = 100.0         # m, assumed drop height
WIND = 5.0        # m/s crosswind, assumed constant
dt = 0.001

def fall(cd, area, label):
    # 3D point mass, drag along relative air velocity, wind along +x
    x = y = 0.0; z = H; vx = vy = vz = 0.0; t = 0.0
    while z > 0:
        wx = WIND  # air moves in +x
        rx, ry, rz = vx - wx, vy, vz
        vr = math.sqrt(rx*rx + ry*ry + rz*rz)
        F = 0.5 * RHO * cd * area * vr
        ax = -F*rx/M
        ay = -F*ry/M
        az = -G - F*rz/M
        vx += ax*dt; vy += ay*dt; vz += az*dt
        x += vx*dt; y += vy*dt; z += vz*dt; t += dt
    v_impact = math.sqrt(vx*vx+vy*vy+vz*vz)
    return t, x, v_impact

def term_speed(cd, area):
    return math.sqrt(2*M*G/(RHO*cd*area))

cases = {
    'rund (d=42.8mm, Cd 1.0)':     (1.0, math.pi/4*0.0428**2),
    'eckig (42.8x36.8, Cd 1.2)':   (1.2, 0.0428*0.0368),
    'rund + Bremse (Cd*A x3)':     (1.0*3, math.pi/4*0.0428**2),
    'eckig + Bremse (Cd*A x3)':    (1.2*3, 0.0428*0.0368),
}
print(f"Annahmen: m={M} kg, H={H} m, Wind={WIND} m/s, Re~{40*0.043/NU:.0f} bei 40 m/s")
for k,(cd,a) in cases.items():
    vt = term_speed(cd,a)
    t,x,vi = fall(cd,a,k)
    print(f"{k:32s} CdA={cd*a*1e3:.2f}e-3 m2  v_term={vt:5.1f} m/s  Fallzeit={t:5.2f} s  Drift={x:6.1f} m  Aufprall={vi:5.1f} m/s")
# required drag area for landing speed target
for target in (10.0, 5.0):
    cda = 2*M*G/(RHO*target**2)
    print(f"Ziel-Aufprall {target} m/s braucht CdA = {cda*1e3:.1f}e-3 m2 (Flaeche ca. {math.sqrt(cda)*100:.0f} x {math.sqrt(cda)*100:.0f} cm bei Cd=1)")
print(f"Abstand bis Endgeschwindigkeit (eckig): {term_speed(1.2,0.0428*0.0368)**2/(2*G):.0f} m")
