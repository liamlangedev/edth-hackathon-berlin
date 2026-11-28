import math
RHO, G, H, WIND, dt = 1.2, 9.81, 100.0, 5.0, 0.002
body_cda = 1.0*math.pi/4*0.0428**2       # round body, Cd 1.0
cone_cda = 1.2*math.pi/4*0.120**2        # cone mouth facing airflow, Cd 1.2
def fall(m, cda):
    z, vx, vy, vz, x, t = H, 0.0, 0.0, 0.0, 0.0, 0.0
    while z > 0:
        rx, ry, rz = vx-WIND, vy, vz
        vr = math.sqrt(rx*rx+ry*ry+rz*rz); F = 0.5*RHO*cda*vr
        vx += -F*rx/m*dt; vy += -F*ry/m*dt; vz += (-G - F*rz/m)*dt
        x += vx*dt; z += vz*dt; t += dt
    return t, x, math.sqrt(vx*vx+vy*vy+vz*vz), math.sqrt(2*m*G/(RHO*cda))
print("Variante                    Masse  v_term  Fallzeit  Drift  Aufprall")
for name, m, cda in [("ohne Kegel", 0.15, body_cda),
                     ("Kegel 1 mm (ca. 30 g)", 0.18, body_cda+cone_cda),
                     ("Kegel 2 mm (ca. 70 g)", 0.22, body_cda+cone_cda)]:
    t, x, vi, vt = fall(m, cda)
    print(f"{name:26s} {m:.2f}  {vt:6.1f}  {t:7.2f}  {x:5.1f}  {vi:7.1f}")
