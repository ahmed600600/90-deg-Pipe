import os, time, math
import FreeCAD, Part, Mesh, MeshPart

t0 = time.perf_counter()

out_dir = "/home/ahmed/90-deg-Pipe/cad"
os.makedirs(out_dir, exist_ok=True)

# Geometry in mm (D = 50 mm, R_c = 75 mm, L_in = 250 mm, L_out = 500 mm)
r = 25.0
Rc = 75.0
Lin = 250.0
Lout = 500.0

p0 = FreeCAD.Vector(0.0, 0.0, 0.0)
p1 = FreeCAD.Vector(Lin, 0.0, 0.0)
p_mid = FreeCAD.Vector(Lin + Rc * math.sin(math.pi / 4.0), Rc - Rc * math.cos(math.pi / 4.0), 0.0)
p2 = FreeCAD.Vector(Lin + Rc, Rc, 0.0)
p3 = FreeCAD.Vector(Lin + Rc, Rc + Lout, 0.0)

e1 = Part.makeLine(p0, p1)
e2 = Part.Arc(p1, p_mid, p2).toShape()
e3 = Part.makeLine(p2, p3)
spine = Part.Wire([e1, e2, e3])

circle = Part.makeCircle(r, p0, FreeCAD.Vector(1.0, 0.0, 0.0))
profile = Part.Wire([circle])

solid = spine.makePipeShell([profile], True, True)
if not solid.isValid():
    raise RuntimeError("Generated solid is invalid!")

# Export STEP (in mm)
step_path = os.path.join(out_dir, "pipeBend.step")
solid.exportStep(step_path)

# Tessellate closed solid as ONE mesh so edges between inlet/walls/outlet share exact vertices (watertight)
mesh = MeshPart.meshFromShape(Shape=solid, LinearDeflection=0.05, AngularDeflection=0.05, Relative=False)

inlet_facets = []
outlet_facets = []
walls_facets = []

for f in mesh.Facets:
    pts = f.Points
    n = f.Normal
    cx = (pts[0][0] + pts[1][0] + pts[2][0]) / 3.0
    cy = (pts[0][1] + pts[1][1] + pts[2][1]) / 3.0
    if abs(cx - 0.0) < 1e-3 and n[0] < -0.99:
        inlet_facets.append((pts, n))
    elif abs(cy - (Rc + Lout)) < 1e-3 and n[1] > 0.99:
        outlet_facets.append((pts, n))
    else:
        walls_facets.append((pts, n))

def write_ascii_stl_section(fh, name, facets, scale=0.001):
    fh.write(f"solid {name}\n")
    for pts, n in facets:
        fh.write(f"  facet normal {n[0]:.8e} {n[1]:.8e} {n[2]:.8e}\n")
        fh.write("    outer loop\n")
        for p in pts:
            fh.write(f"      vertex {p[0]*scale:.9e} {p[1]*scale:.9e} {p[2]*scale:.9e}\n")
        fh.write("    endloop\n")
        fh.write("  endfacet\n")
    fh.write(f"endsolid {name}\n")

for region_name, facets in [("inlet", inlet_facets), ("outlet", outlet_facets), ("walls", walls_facets)]:
    with open(os.path.join(out_dir, f"{region_name}.stl"), "w") as fh:
        write_ascii_stl_section(fh, region_name, facets, scale=0.001)

combined_stl = os.path.join(out_dir, "pipeBend.stl")
with open(combined_stl, "w") as fh:
    write_ascii_stl_section(fh, "inlet", inlet_facets, scale=0.001)
    write_ascii_stl_section(fh, "outlet", outlet_facets, scale=0.001)
    write_ascii_stl_section(fh, "walls", walls_facets, scale=0.001)

t_cad = time.perf_counter() - t0
bb = solid.BoundBox
expected_vol = math.pi * (r**2) * (Lin + 0.5 * math.pi * Rc + Lout)
print(f"CAD_TIME_SEC={t_cad:.4f}")
print(f"SOLID_VALID={solid.isValid()} VOLUME_MM3={solid.Volume:.2f} EXPECTED_MM3={expected_vol:.2f}")
print(f"BBOX_MM: X=[{bb.XMin:.4f}, {bb.XMax:.4f}] Y=[{bb.YMin:.4f}, {bb.YMax:.4f}] Z=[{bb.ZMin:.4f}, {bb.ZMax:.4f}]")
print(f"FACETS: total={mesh.CountFacets} inlet={len(inlet_facets)} outlet={len(outlet_facets)} walls={len(walls_facets)}")
import sys
sys.exit(0)

