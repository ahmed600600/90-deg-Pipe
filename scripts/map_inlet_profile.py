#!/usr/bin/env python3
"""Map fully-developed radial profile (U, k, omega) onto a 3D OpenFOAM case's inlet patch."""
import argparse
import csv
import math
import os
import re
import numpy as np


def strip_of_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//.*?$", "", text, flags=re.M)
    return text


def parse_points(poly_dir):
    with open(os.path.join(poly_dir, "points")) as fh:
        raw = strip_of_comments(fh.read())
    m = re.search(r"^\s*(\d+)\s*\(", raw, flags=re.M)
    n_pts = int(m.group(1))
    body = raw[m.end():]
    pts = np.empty((n_pts, 3), dtype=np.float64)
    # Match (x y z)
    matches = re.findall(r"\(\s*([^\s()]+)\s+([^\s()]+)\s+([^\s()]+)\s*\)", body)
    if len(matches) < n_pts:
        raise RuntimeError(f"Expected {n_pts} points, parsed {len(matches)}")
    for i in range(n_pts):
        pts[i, 0] = float(matches[i][0])
        pts[i, 1] = float(matches[i][1])
        pts[i, 2] = float(matches[i][2])
    return pts


def parse_boundary_inlet(poly_dir, patch_name="inlet"):
    with open(os.path.join(poly_dir, "boundary")) as fh:
        raw = strip_of_comments(fh.read())
    m = re.search(rf"\b{re.escape(patch_name)}\s*\{{(.*?)\}}", raw, flags=re.S)
    if not m:
        raise RuntimeError(f"Patch '{patch_name}' not found in {poly_dir}/boundary")
    block = m.group(1)
    n_faces = int(re.search(r"nFaces\s+(\d+)\s*;", block).group(1))
    start_face = int(re.search(r"startFace\s+(\d+)\s*;", block).group(1))
    return start_face, n_faces


def parse_faces_slice(poly_dir, start_face, n_faces):
    with open(os.path.join(poly_dir, "faces")) as fh:
        raw = strip_of_comments(fh.read())
    m = re.search(r"^\s*(\d+)\s*\(", raw, flags=re.M)
    body = raw[m.end():]
    # Fast line-or-token parsing of faces up to start_face + n_faces
    face_tokens = re.findall(r"\d+\s*\([^)]+\)", body)
    selected = face_tokens[start_face : start_face + n_faces]
    if len(selected) != n_faces:
        raise RuntimeError(f"Expected {n_faces} inlet faces, got {len(selected)}")
    faces = []
    for tok in selected:
        inside = tok[tok.find("(") + 1 : tok.find(")")]
        faces.append([int(x) for x in inside.split()])
    return faces


def face_center_and_area(pts, f_ids):
    verts = pts[f_ids]
    c0 = verts.mean(axis=0)
    area_vec = np.zeros(3, dtype=np.float64)
    n = len(verts)
    for i in range(n):
        v1 = verts[i] - c0
        v2 = verts[(i + 1) % n] - c0
        area_vec += 0.5 * np.cross(v1, v2)
    area = np.linalg.norm(area_vec)
    # Exact area-weighted centroid
    if area > 0:
        centroid = np.zeros(3, dtype=np.float64)
        for i in range(n):
            v1 = verts[i] - c0
            v2 = verts[(i + 1) % n] - c0
            tri_a = 0.5 * np.linalg.norm(np.cross(v1, v2))
            tri_c = (c0 + verts[i] + verts[(i + 1) % n]) / 3.0
            centroid += tri_a * tri_c
        centroid /= area
    else:
        centroid = c0
    return centroid, area


def load_profile(csv_path):
    r_vals, ux_vals, k_vals, om_vals = [], [], [], []
    with open(csv_path) as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            r_vals.append(float(row["r"]))
            ux_vals.append(float(row["Ux"]))
            k_vals.append(float(row["k"]))
            om_vals.append(float(row["omega"]))
    return np.array(r_vals), np.array(ux_vals), np.array(k_vals), np.array(om_vals)


def write_field_file(path, cls, dims, object_name, internal_val, boundary_lines):
    lines = [
        "FoamFile",
        "{",
        "    format      ascii;",
        f"    class       {cls};",
        '    location    "0";',
        f"    object      {object_name};",
        "}",
        "",
        f"dimensions      [{dims}];",
        "",
        f"internalField   {internal_val};",
        "",
        "boundaryField",
        "{",
        '    #includeEtc "caseDicts/setConstraintTypes"',
        "",
    ] + boundary_lines + ["}", ""]
    with open(path, "w") as fh:
        fh.write("\n".join(lines))


def map_case(case_dir, profile_csv, Ub=1.004):
    poly_dir = os.path.join(case_dir, "constant", "polyMesh")
    pts = parse_points(poly_dir)
    start_face, n_faces = parse_boundary_inlet(poly_dir, "inlet")
    faces = parse_faces_slice(poly_dir, start_face, n_faces)

    r_prof, ux_prof, k_prof, om_prof = load_profile(profile_csv)

    radii = np.empty(n_faces, dtype=np.float64)
    areas = np.empty(n_faces, dtype=np.float64)
    for i, f_ids in enumerate(faces):
        c, a = face_center_and_area(pts, f_ids)
        radii[i] = math.hypot(c[1], c[2])
        areas[i] = a

    # Clamp to profile range
    r_clamped = np.clip(radii, r_prof[0], r_prof[-1])
    ux_face = np.interp(r_clamped, r_prof, ux_prof)
    k_face = np.interp(r_clamped, r_prof, k_prof)
    om_face = np.interp(r_clamped, r_prof, om_prof)

    # Normalize discrete bulk velocity on patch to Ub = 1.004 m/s
    total_area = np.sum(areas)
    discrete_ub = np.sum(ux_face * areas) / total_area
    scale = Ub / discrete_ub
    ux_face *= scale

    u_list_lines = [
        "    inlet",
        "    {",
        "        type            fixedValue;",
        f"        value           nonuniform List<vector>\n{n_faces}\n(",
    ]
    for v in ux_face:
        u_list_lines.append(f"({v:.10e} 0 0)")
    u_list_lines += [");", "    }", "", "    outlet", "    {", "        type            zeroGradient;", "    }", "", "    walls", "    {", "        type            noSlip;", "    }"]
    write_field_file(os.path.join(case_dir, "0", "U"), "volVectorField", "velocity", "U", "uniform (0 0 0)", u_list_lines)

    k_list_lines = [
        "    inlet",
        "    {",
        "        type            fixedValue;",
        f"        value           nonuniform List<scalar>\n{n_faces}\n(",
    ] + [f"{val:.10e}" for val in k_face] + [
        ");",
        "    }",
        "",
        "    outlet",
        "    {",
        "        type            inletOutlet;",
        "        inletValue      uniform 2.59e-3;",
        "    }",
        "",
        "    walls",
        "    {",
        "        type            kLowReWallFunction;",
        "        value           uniform 1e-10;",
        "    }",
    ]
    write_field_file(os.path.join(case_dir, "0", "k"), "volScalarField", "turbulentKineticEnergy", "k", "uniform 2.59e-3", k_list_lines)

    om_list_lines = [
        "    inlet",
        "    {",
        "        type            fixedValue;",
        f"        value           nonuniform List<scalar>\n{n_faces}\n(",
    ] + [f"{val:.10e}" for val in om_face] + [
        ");",
        "    }",
        "",
        "    outlet",
        "    {",
        "        type            inletOutlet;",
        "        inletValue      uniform 26.6;",
        "    }",
        "",
        "    walls",
        "    {",
        "        type            omegaWallFunction;",
        "        value           uniform 1e4;",
        "    }",
    ]
    write_field_file(os.path.join(case_dir, "0", "omega"), "volScalarField", "turbulentOmega", "omega", "uniform 26.6", om_list_lines)

    p_lines = [
        "    inlet",
        "    {",
        "        type            zeroGradient;",
        "    }",
        "",
        "    outlet",
        "    {",
        "        type            fixedValue;",
        "        value           uniform 0;",
        "    }",
        "",
        "    walls",
        "    {",
        "        type            zeroGradient;",
        "    }",
    ]
    write_field_file(os.path.join(case_dir, "0", "p"), "volScalarField", "kinematicPressure", "p", "uniform 0", p_lines)

    nut_lines = [
        "    inlet",
        "    {",
        "        type            calculated;",
        "        value           uniform 0;",
        "    }",
        "",
        "    outlet",
        "    {",
        "        type            calculated;",
        "        value           uniform 0;",
        "    }",
        "",
        "    walls",
        "    {",
        "        type            nutLowReWallFunction;",
        "        value           uniform 0;",
        "    }",
    ]
    write_field_file(os.path.join(case_dir, "0", "nut"), "volScalarField", "turbulentViscosity", "nut", "uniform 0", nut_lines)

    print(
        f"Mapped inlet onto {case_dir}: n_faces={n_faces}, area={total_area:.8e} m^2, "
        f"Ub_in={np.sum(ux_face*areas)/total_area:.6f} m/s, scale={scale:.6f}"
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--profile", default="/home/ahmed/90-deg-Pipe/scripts/developed_inlet_profile.csv")
    ap.add_argument("--ub", type=float, default=1.004)
    args = ap.parse_args()
    map_case(args.case, args.profile, args.ub)
