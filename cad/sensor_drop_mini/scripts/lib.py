import math, numpy as np, trimesh
from shapely.geometry import Point, Polygon, LineString
from shapely.ops import unary_union
from trimesh.transformations import rotation_matrix as RM, translation_matrix as TM
E = 'manifold'
def U(ms): ms=[m for m in ms if m is not None]; return ms[0] if len(ms)==1 else trimesh.boolean.union(ms, engine=E)
def D(a, bs): return trimesh.boolean.difference([a]+list(bs), engine=E)
def I(a, b): return trimesh.boolean.intersection([a, b], engine=E)
def box(x0,x1,y0,y1,z0,z1):
    m=trimesh.creation.box(extents=(x1-x0,y1-y0,z1-z0)); m.apply_translation(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2)); return m
def cylz(r,z0,z1,cx=0,cy=0,sec=96):
    m=trimesh.creation.cylinder(radius=r,height=z1-z0,sections=sec); m.apply_translation((cx,cy,(z0+z1)/2)); return m
def cylx(r,x0,x1,cy=0,cz=0,sec=48):
    m=cylz(r,x0,x1,sec=sec); m.apply_transform(np.array([[0,0,1,0],[1,0,0,0],[0,1,0,0],[0,0,0,1]],float))  # (x,y,z)->(z,x,y)
    m.apply_translation((0,cy,cz)); return m
def tube(ri,ro,z0,z1,sec=160):
    p=Point(0,0).buffer(ro,resolution=sec//4).difference(Point(0,0).buffer(ri,resolution=sec//4))
    m=trimesh.creation.extrude_polygon(p,z1-z0); m.apply_translation((0,0,z0)); return m
def plate_xz(poly, y0, t):
    """shapely polygon in (x,z) -> plate with y in [y0, y0+t]"""
    m=trimesh.creation.extrude_polygon(poly,t)            # (u,v,h)
    m.apply_transform(np.array([[1,0,0,0],[0,0,1,0],[0,1,0,0],[0,0,0,1]],float))  # -> (u,h,v)
    m.apply_translation((0,y0,0)); return m
def plate_yz(poly, x0, t):
    """shapely polygon in (y,z) -> plate with x in [x0, x0+t]"""
    m=trimesh.creation.extrude_polygon(poly,t)
    m.apply_transform(np.array([[0,0,1,0],[1,0,0,0],[0,1,0,0],[0,0,0,1]],float))  # (u,v,h)->(h,u,v)
    m.apply_translation((x0,0,0)); return m
def rotz(m, deg):
    m=m.copy(); m.apply_transform(RM(math.radians(deg),[0,0,1])); return m
def spline_poly(n=25, ro=2.40, ri=2.00, cl=0.15):
    pts=[]
    for k in range(2*n):
        a=2*math.pi*k/(2*n); r=(ro if k%2==0 else ri)+cl
        pts.append((r*math.cos(a), r*math.sin(a)))
    return Polygon(pts)
def hull(pts): return trimesh.convex.convex_hull(np.array(pts,float))
