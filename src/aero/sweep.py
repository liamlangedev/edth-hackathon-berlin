import math
RHO, G = 1.2, 9.81
H, WIND, dt = 100.0, 5.0, 0.002
def fall(m, cda):
    x = z = 0.0; z = H; vx = vy = vz = 0.0; t = 0.0
    while z > 0:
        rx, ry, rz = vx - WIND, vy, vz
        vr = math.sqrt(rx*rx+ry*ry+rz*rz)
        F = 0.5*RHO*cda*vr
        vx += (-F*rx/m)*dt; vy += (-F*ry/m)*dt; vz += (-G - F*rz/m)*dt
        x += vx*dt; z += vz*dt; t += dt
    return t, x, math.sqrt(vx*vx+vy*vy+vz*vz)
def body(shape):
    return {'rund': (1.0, math.pi/4*0.0428**2), 'eckig': (1.2, 0.0428*0.0368)}[shape]
rows = []
for m in (0.15, 0.25):
    for shape in ('rund','eckig'):
        cd_b, a_b = body(shape)
        for D in (0, 0.08, 0.12, 0.16):
            cda = cd_b*a_b + (1.2*math.pi/4*D*D if D else 0)
            vt = math.sqrt(2*m*G/(RHO*cda))
            t, x, vi = fall(m, cda)
            rows.append((m, shape, int(D*1000), cda*1e3, vt, t, x, vi))
print("m[kg] Form   Kegel-Ø[mm] CdA[e-3] v_term[m/s] Fallzeit[s] Drift[m] Aufprall[m/s]")
for r in rows:
    print(f"{r[0]:.2f} {r[1]:6s} {r[2]:6d} {r[3]:9.2f} {r[4]:9.1f} {r[5]:9.2f} {r[6]:8.1f} {r[7]:9.1f}")
