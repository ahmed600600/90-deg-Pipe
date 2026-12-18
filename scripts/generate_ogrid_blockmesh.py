#!/usr/bin/env python3
"""Generate a 5-block O-grid blockMeshDict for the 90-degree pipe bend (OpenFOAM 14)."""
import argparse
import math
import os


def frame_at_section(sec_type, theta=0.0, s_offset=0.0):
    Rc = 0.075
    Lin = 0.25
    if sec_type == "inlet":
        C = (s_offset, 0.0, 0.0)
        n1 = (0.0, 1.0, 0.0)
        n2 = (0.0, 0.0, 1.0)
    elif sec_type == "bend":
        C = (Lin + Rc * math.sin(theta), Rc * (1.0 - math.cos(theta)), 0.0)
        n1 = (-math.sin(theta), math.cos(theta), 0.0)
        n2 = (0.0, 0.0, 1.0)
    elif sec_type == "outlet":
        C = (Lin + Rc, Rc + s_offset, 0.0)
        n1 = (-1.0, 0.0, 0.0)
        n2 = (0.0, 0.0, 1.0)
    else:
        raise ValueError(sec_type)
    return C, n1, n2


def pt(C, n1, n2, u, v):
    return (
        C[0] + u * n1[0] + v * n2[0],
        C[1] + u * n1[1] + v * n2[1],
        C[2] + u * n1[2] + v * n2[2],
    )


def compute_total_grading(n_cells, dy_end):
    """Solve for total simpleGrading ratio G = dy_end / dy_start given segment length L and n_cells."""
    # Not needed directly if we solve cell ratio r_g for L_radial:
    raise NotImplementedError


def solve_grading_ratio(L_seg, n_cells, dy_wall):
    """Find r_total = dy_wall / dy_core (< 1) so last cell equals dy_wall."""
    # Last cell = L_seg * (1 - q) / (1 - q^n) if geometric step q < 1,
    # Wait: in OpenFOAM simpleGrading(G), cell sizes vary by q = G^(1/(n-1)) from start to end:
    # size_0 * (1 + q + ... + q^(n-1)) = L_seg => size_{n-1} = size_0 * q^(n-1) = L_seg * G * (q - 1) / (G*q - 1)?
    # Actually size_0 = L_seg * (q - 1) / (q^n - 1), and size_{n-1} = size_0 * q^(n-1).
    # Bisection on G in (1e-4, 1.0):
    lo, hi = 1e-4, 0.9999
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        q = mid ** (1.0 / (n_cells - 1))
        size_last = L_seg * (q - 1.0) / (q**n_cells - 1.0) * (q ** (n_cells - 1))
        if size_last < dy_wall:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def generate_blockmesh(out_path, nc=14, nr=30, n_in=60, n_bend_seg=18, n_out=110, dy_wall=1.8e-5, use_project=True):
    r = 0.025
    d_o = r / math.sqrt(2.0)
    a = 0.42 * r
    r_mid = 0.47 * r

    # Effective radial span from curved inner square edge/corner to outer circle
    L_rad_edge = r - r_mid  # ~0.01325 m
    gr = solve_grading_ratio(L_rad_edge, nr, dy_wall)

    # Axial grading: finer near bend entrance (G_in < 1) and finer near bend exit (G_out > 1)
    g_in = 0.45
    g_out = 1.0 / 0.35

    sections = [
        ("inlet", 0.0, 0.0),
        ("bend", 0.0, 0.0),
        ("bend", math.radians(30.0), 0.0),
        ("bend", math.radians(60.0), 0.0),
        ("bend", math.radians(90.0), 0.0),
        ("outlet", 0.0, 0.50),
    ]

    local_uv = {
        "O0": ( d_o,  d_o),
        "O1": (-d_o,  d_o),
        "O2": (-d_o, -d_o),
        "O3": ( d_o, -d_o),
        "I0": ( a,    a),
        "I1": (-a,    a),
        "I2": (-a,   -a),
        "I3": ( a,   -a),
    }
    order = ["O0", "O1", "O2", "O3", "I0", "I1", "I2", "I3"]

    vertices = []
    vmap = {}
    idx = 0
    for k, (stype, th, soff) in enumerate(sections):
        C, n1, n2 = frame_at_section(stype, th, soff)
        for name in order:
            u, v = local_uv[name]
            p = pt(C, n1, n2, u, v)
            vertices.append((idx, f"{name}_s{k}", p))
            vmap[(name, k)] = idx
            idx += 1

    blocks = []
    seg_info = [
        (0, 1, n_in, g_in),
        (1, 2, n_bend_seg, 1.0),
        (2, 3, n_bend_seg, 1.0),
        (3, 4, n_bend_seg, 1.0),
        (4, 5, n_out, g_out),
    ]
    for k0, k1, nz, gz in seg_info:
        # 1. Core
        blocks.append((
            (vmap[("I2", k0)], vmap[("I3", k0)], vmap[("I0", k0)], vmap[("I1", k0)],
             vmap[("I2", k1)], vmap[("I3", k1)], vmap[("I0", k1)], vmap[("I1", k1)]),
            (nc, nc, nz), (1.0, 1.0, gz)
        ))
        # 2-5. Outer ring blocks (right, top, left, bottom)
        ring_pairs = [("I3", "O3", "O0", "I0"), ("I0", "O0", "O1", "I1"), ("I1", "O1", "O2", "I2"), ("I2", "O2", "O3", "I3")]
        for a0, b0, b1, a1 in ring_pairs:
            blocks.append((
                (vmap[(a0, k0)], vmap[(b0, k0)], vmap[(b1, k0)], vmap[(a1, k0)],
                 vmap[(a0, k1)], vmap[(b0, k1)], vmap[(b1, k1)], vmap[(a1, k1)]),
                (nr, nc, nz), (gr, 1.0, gz)
            ))

    edges = []
    for k, (stype, th, soff) in enumerate(sections):
        C, n1, n2 = frame_at_section(stype, th, soff)
        # Outer circle arcs
        edges.append(("arc", vmap[("O0", k)], vmap[("O1", k)], pt(C, n1, n2, 0.0, r)))
        edges.append(("arc", vmap[("O1", k)], vmap[("O2", k)], pt(C, n1, n2, -r, 0.0)))
        edges.append(("arc", vmap[("O2", k)], vmap[("O3", k)], pt(C, n1, n2, 0.0, -r)))
        edges.append(("arc", vmap[("O3", k)], vmap[("O0", k)], pt(C, n1, n2, r, 0.0)))
        # Inner rounded square arcs
        edges.append(("arc", vmap[("I0", k)], vmap[("I1", k)], pt(C, n1, n2, 0.0, r_mid)))
        edges.append(("arc", vmap[("I1", k)], vmap[("I2", k)], pt(C, n1, n2, -r_mid, 0.0)))
        edges.append(("arc", vmap[("I2", k)], vmap[("I3", k)], pt(C, n1, n2, 0.0, -r_mid)))
        edges.append(("arc", vmap[("I3", k)], vmap[("I0", k)], pt(C, n1, n2, r_mid, 0.0)))

    # Toroidal arcs along bend segments (sections 1->2, 2->3, 3->4)
    for k0, th0, th1 in [(1, 0.0, 30.0), (2, 30.0, 60.0), (3, 60.0, 90.0)]:
        th_mid = math.radians(0.5 * (th0 + th1))
        C_m, n1_m, n2_m = frame_at_section("bend", th_mid, 0.0)
        for name in order:
            u, v = local_uv[name]
            edges.append(("arc", vmap[(name, k0)], vmap[(name, k0 + 1)], pt(C_m, n1_m, n2_m, u, v)))

    # Faces to project onto walls.stl on bend segments (and straight segments for consistency)
    proj_faces = []
    wall_faces = []
    outer_edges = [("O0", "O1"), ("O1", "O2"), ("O2", "O3"), ("O3", "O0")]
    for k0 in range(5):
        k1 = k0 + 1
        for pA, pB in outer_edges:
            quad = (vmap[(pA, k0)], vmap[(pB, k0)], vmap[(pB, k1)], vmap[(pA, k1)])
            wall_faces.append(quad)
            if use_project and 1 <= k0 <= 3:
                proj_faces.append(quad)

    inlet_faces = [
        (vmap[("I2", 0)], vmap[("I1", 0)], vmap[("I0", 0)], vmap[("I3", 0)]),
        (vmap[("I3", 0)], vmap[("I0", 0)], vmap[("O0", 0)], vmap[("O3", 0)]),
        (vmap[("I0", 0)], vmap[("I1", 0)], vmap[("O1", 0)], vmap[("O0", 0)]),
        (vmap[("I1", 0)], vmap[("I2", 0)], vmap[("O2", 0)], vmap[("O1", 0)]),
        (vmap[("I2", 0)], vmap[("I3", 0)], vmap[("O3", 0)], vmap[("O2", 0)]),
    ]
    outlet_faces = [
        (vmap[("I2", 5)], vmap[("I3", 5)], vmap[("I0", 5)], vmap[("I1", 5)]),
        (vmap[("I3", 5)], vmap[("O3", 5)], vmap[("O0", 5)], vmap[("I0", 5)]),
        (vmap[("I0", 5)], vmap[("O0", 5)], vmap[("O1", 5)], vmap[("I1", 5)]),
        (vmap[("I1", 5)], vmap[("O1", 5)], vmap[("O2", 5)], vmap[("I2", 5)]),
        (vmap[("I2", 5)], vmap[("O2", 5)], vmap[("O3", 5)], vmap[("I3", 5)]),
    ]

    total_cells = (nc * nc + 4 * nr * nc) * (n_in + 3 * n_bend_seg + n_out)

    lines = [
        "FoamFile",
        "{",
        "    format      ascii;",
        "    class       dictionary;",
        '    location    "system";',
        "    object      blockMeshDict;",
        "}",
        f"// 5-block O-grid 90-deg pipe bend: Nc={nc}, Nr={nr}, dy_wall={dy_wall:.2e} m, gr={gr:.6f}, totalCells={total_cells}",
        "",
    ]
    if use_project:
        lines += [
            "geometry",
            "{",
            "    walls",
            "    {",
            "        type triSurface;",
            '        file "walls.stl";',
            "    }",
            "}",
            "",
        ]
    lines.append("vertices\n(")
    for vid, comment, p in vertices:
        lines.append(f"    ({p[0]:.10e} {p[1]:.10e} {p[2]:.10e}) // {vid}: {comment}")
    lines.append(");\n")

    lines.append("blocks\n(")
    for vs, counts, grad in blocks:
        lines.append(
            f"    hex ({' '.join(map(str, vs))}) ({counts[0]} {counts[1]} {counts[2]}) "
            f"simpleGrading ({grad[0]:.6f} {grad[1]:.6f} {grad[2]:.6f})"
        )
    lines.append(");\n")

    lines.append("edges\n(")
    for etype, a0, a1, p in edges:
        lines.append(f"    {etype} {a0} {a1} ({p[0]:.10e} {p[1]:.10e} {p[2]:.10e})")
    lines.append(");\n")

    if proj_faces:
        lines.append("faces\n(")
        for q in proj_faces:
            lines.append(f"    project ({' '.join(map(str, q))}) walls")
        lines.append(");\n")

    lines.append("boundary\n(")
    lines.append("    inlet\n    {\n        type patch;\n        faces\n        (")
    for q in inlet_faces:
        lines.append(f"            ({' '.join(map(str, q))})")
    lines.append("        );\n    }")

    lines.append("    outlet\n    {\n        type patch;\n        faces\n        (")
    for q in outlet_faces:
        lines.append(f"            ({' '.join(map(str, q))})")
    lines.append("        );\n    }")

    lines.append("    walls\n    {\n        type wall;\n        faces\n        (")
    for q in wall_faces:
        lines.append(f"            ({' '.join(map(str, q))})")
    lines.append("        );\n    }")
    lines.append(");\n")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as fh:
        fh.write("\n".join(lines))
    return total_cells, gr


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--nc", type=int, default=14)
    ap.add_argument("--nr", type=int, default=30)
    ap.add_argument("--n-in", type=int, default=60)
    ap.add_argument("--n-bend-seg", type=int, default=18)
    ap.add_argument("--n-out", type=int, default=110)
    ap.add_argument("--dy-wall", type=float, default=1.8e-5)
    ap.add_argument("--no-project", action="store_true")
    args = ap.parse_args()
    cells, gr = generate_blockmesh(
        args.out, args.nc, args.nr, args.n_in, args.n_bend_seg, args.n_out, args.dy_wall, not args.no_project
    )
    print(f"Wrote {args.out}: totalCells={cells}, gr={gr:.6f}")
