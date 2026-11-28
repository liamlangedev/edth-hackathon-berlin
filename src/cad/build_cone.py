import struct, sys, math
TAIL_IN, OUT_TAIL, OUT_CONE = sys.argv[1], sys.argv[2], sys.argv[3]
N = 64                      # segments around the axis
Z0 = 290.0                  # top of tail
# (r, z) profile of the shell, closed polygon; cone mouth at Z0 (open, facing down), apex with antenna hole
prof = [(3.0, 350.0), (8.0, 350.0), (60.0, Z0), (58.0, Z0), (6.0, 348.0), (3.0, 348.0)]
def tris_of_profile(prof, N):
    cr = sum(p[0] for p in prof)/len(prof); cz = sum(p[1] for p in prof)/len(prof)
    out = []
    for i in range(len(prof)):
        (r1, z1), (r2, z2) = prof[i], prof[(i+1) % len(prof)]
        # outward 2D normal of this edge (relative to profile centroid)
        nr, nz = (z2-z1), -(r2-r1)
        mr, mz = (r1+r2)/2, (z1+z2)/2
        if nr*(mr-cr) + nz*(mz-cz) < 0: nr, nz = -nr, -nz
        L = math.hypot(nr, nz); nr, nz = nr/L, nz/L
        for k in range(N):
            a0, a1 = 2*math.pi*k/N, 2*math.pi*(k+1)/N
            def P(r, z, a): return (r*math.cos(a), r*math.sin(a), z)
            A = P(r1, z1, a0); B = P(r2, z2, a0); C = P(r2, z2, a1); D = P(r1, z1, a1)
            nrm = (nr*math.cos((a0+a1)/2), nr*math.sin((a0+a1)/2), nz)
            for tri in ((A, B, C), (A, C, D)):
                out.append(orient(tri, nrm))
    return out
def sub(a,b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def cross(a,b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def dot(a,b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def orient(tri, nrm):
    n = cross(sub(tri[1],tri[0]), sub(tri[2],tri[0]))
    if dot(n, nrm) < 0: tri = (tri[0], tri[2], tri[1])
    return tri
def read_bin(path):
    d = open(path,'rb').read(); n = struct.unpack_from('<I', d, 80)[0]; T = []
    for i in range(n):
        v = struct.unpack_from('<12fH', d, 84+50*i)
        T.append((tuple(v[3:6]), tuple(v[6:9]), tuple(v[9:12])))
    return T
def write_bin(path, T):
    with open(path,'wb') as f:
        f.write(b'\0'*80); f.write(struct.pack('<I', len(T)))
        for t in T:
            n = cross(sub(t[1],t[0]), sub(t[2],t[0])); L = math.sqrt(dot(n,n)) or 1
            f.write(struct.pack('<12fH', n[0]/L, n[1]/L, n[2]/L, *t[0], *t[1], *t[2], 0))
def volume(T):
    return sum(dot(t[0], cross(t[1], t[2])) for t in T)/6
def bbox(T):
    pts = [p for t in T for p in t]
    return [(min(p[i] for p in pts), max(p[i] for p in pts)) for i in range(3)]
cone = tris_of_profile(prof, N)
# three rectangular struts from tail top to cone inner wall (6 x 6 mm, radial 33..39 mm)
def box(x0,x1,y0,y1,z0,z1):
    v = [(x,y,z) for x in (x0,x1) for y in (y0,y1) for z in (z0,z1)]
    faces = [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    T = []
    for q in faces:
        T.append((v[q[0]], v[q[1]], v[q[2]])); T.append((v[q[0]], v[q[2]], v[q[3]]))
    return T
struts = []
for ang in (0, 120, 240):
    a = math.radians(ang)
    # build axis-aligned strut at +X, then rotate
    s = box(33, 39, -3, 3, Z0-1, 316)
    rot = lambda p: (p[0]*math.cos(a)-p[1]*math.sin(a), p[0]*math.sin(a)+p[1]*math.cos(a), p[2])
    struts += [tuple(rot(p) for p in t) for t in s]
cone_all = cone + struts
tail = read_bin(TAIL_IN)
write_bin(OUT_TAIL, tail + cone_all)
write_bin(OUT_CONE, cone_all)
print('tail triangles', len(tail), '+ cone/struts', len(cone_all), '=', len(tail)+len(cone_all))
print('cone-part volume (cm^3, signed):', round(volume(cone_all)/1000,1))
print('bbox new tail file X/Y/Z:', [tuple(round(x,1) for x in b) for b in bbox(tail+cone_all)])
