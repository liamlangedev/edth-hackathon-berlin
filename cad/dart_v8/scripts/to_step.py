"""STL -> STEP (Volumenkoerper aus Dreiecken, koplanare Flaechen zusammengefasst), Pruefung durch Wiedereinlesen."""
import sys, json, trimesh, numpy as np
from OCP.gp import gp_Pnt
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace, BRepBuilderAPI_Sewing, BRepBuilderAPI_MakeSolid
from OCP.TopoDS import TopoDS
from OCP.TopAbs import TopAbs_SHELL, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.ShapeFix import ShapeFix_Solid
from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs, STEPControl_Reader
from OCP.Interface import Interface_Static
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.IFSelect import IFSelect_RetDone
def to_solid(mesh):
    sew = BRepBuilderAPI_Sewing(1e-4)
    V = mesh.vertices
    for f in mesh.faces:
        p = BRepBuilderAPI_MakePolygon(*[gp_Pnt(*map(float, V[i])) for i in f], True)
        sew.Add(BRepBuilderAPI_MakeFace(p.Wire(), True).Face())
    sew.Perform()
    ex = TopExp_Explorer(sew.SewedShape(), TopAbs_SHELL)
    ms = BRepBuilderAPI_MakeSolid()
    while ex.More(): ms.Add(TopoDS.Shell_s(ex.Current())); ex.Next()
    fix = ShapeFix_Solid(ms.Solid()); fix.Perform()
    u = ShapeUpgrade_UnifySameDomain(fix.Solid(), True, True, True); u.Build()
    if BRepCheck_Analyzer(u.Shape()).IsValid(): return u.Shape()
    from OCP.ShapeFix import ShapeFix_Shape
    f2 = ShapeFix_Shape(u.Shape()); f2.Perform()
    if BRepCheck_Analyzer(f2.Shape()).IsValid(): return f2.Shape()
    return fix.Solid()   # ohne Flaechen-Zusammenfassung (mehr Facetten, aber gueltig)
def vol(s):
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(s, g); return abs(g.Mass())
def nfaces(s):
    ex = TopExp_Explorer(s, TopAbs_FACE); n = 0
    while ex.More(): n += 1; ex.Next()
    return n
Interface_Static.SetCVal_s("write.step.unit", "MM")
names = sys.argv[1:]
res = {}
for n in names:
    m = trimesh.load(f'out/{n}.stl')
    m.merge_vertices(digits_vertex=3)
    m.update_faces(m.nondegenerate_faces(height=1e-6)); m.remove_unreferenced_vertices(); m.fix_normals()
    assert m.is_watertight, n
    s = to_solid(m)
    w = STEPControl_Writer(); w.Transfer(s, STEPControl_AsIs); w.Write(f'out/step/{n}.step')
    r = STEPControl_Reader(); ok = r.ReadFile(f'out/step/{n}.step') == IFSelect_RetDone; r.TransferRoots(); s2 = r.OneShape()
    valid = BRepCheck_Analyzer(s2).IsValid(); v2 = vol(s2)
    dev = (v2 - m.volume) / m.volume * 100
    res[n] = dict(gelesen=ok, gueltig=bool(valid), vol_stl=round(m.volume, 1), vol_step=round(v2, 1), abw_pct=round(dev, 3), flaechen=nfaces(s2))
    print(n, res[n], flush=True)
json.dump(res, open(f'out/step/pruefung_{names[0][:2]}.json', 'w'), indent=1)
