#!/usr/bin/env python3
"""Quantitative V&V, GCI, Ito/Idelchik, and Dean vortex analysis across all three 3D cases."""
import glob
import json
import math
import os
import re
import numpy as np
import vtk
from scipy.interpolate import griddata
from vtk.util.numpy_support import vtk_to_numpy

RHO = 998.2
NU = 1.004e-6
D = 0.05
R_PIPE = 0.025
RC = 0.075
UB = 1.004
RE = UB * D / NU
Q_DYN = 0.5 * RHO * UB**2

CASES = [
    ("ogrid_med", "01_blockMesh_Ogrid", "701", "0", "blockMesh O-Grid (Medium)"),
    ("ogrid_fine", "01b_blockMesh_Ogrid_Fine", "2000", "1500", "blockMesh O-Grid (Fine)"),
    ("snappy_layers", "02_snappyHexMesh_layers", "1200", "0", "FreeCAD + snappyHexMesh + 16 Layers"),
]


def last_data_row(path):
    with open(path) as fh:
        lines = [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    return lines[-1].split()


def parse_checkmesh(cdir):
    txt = open(os.path.join(cdir, "log.checkMesh")).read()
    cells = int(re.search(r"cells:\s+(\d+)", txt).group(1))
    non_max = float(re.search(r"Mesh non-orthogonality Max:\s+([\d.e+-]+)", txt).group(1))
    non_avg = float(re.search(r"average:\s+([\d.e+-]+)", txt).group(1))
    skew = float(re.search(r"Max skewness\s*=\s*([\d.e+-]+)", txt).group(1))
    mesh_ok = "Mesh OK." in txt
    return {
        "cells": cells,
        "non_orth_max_deg": non_max,
        "non_orth_avg_deg": non_avg,
        "max_skewness": skew,
        "mesh_ok": mesh_ok,
    }


def read_polydata_stats(vtk_path, normal_vec):
    reader = vtk.vtkPolyDataReader()
    reader.SetFileName(vtk_path)
    reader.Update()
    tri = vtk.vtkTriangleFilter()
    tri.SetInputData(reader.GetOutput())
    tri.Update()
    p2c = vtk.vtkPointDataToCellData()
    p2c.SetInputData(tri.GetOutput())
    p2c.PassPointDataOn()
    p2c.Update()
    cpoly = p2c.GetOutput()
    pts = vtk_to_numpy(cpoly.GetPoints().GetData())
    p_arr = vtk_to_numpy(cpoly.GetCellData().GetArray("p"))
    u_arr = vtk_to_numpy(cpoly.GetCellData().GetArray("U"))
    n_cells = cpoly.GetNumberOfCells()
    areas = np.empty(n_cells)
    for i in range(n_cells):
        cell = cpoly.GetCell(i)
        p0 = pts[cell.GetPointId(0)]
        p1 = pts[cell.GetPointId(1)]
        p2 = pts[cell.GetPointId(2)]
        areas[i] = 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0))
    n = np.array(normal_vec, dtype=float)
    n /= np.linalg.norm(n)
    un = np.abs(u_arr @ n)
    pt_arr = p_arr + 0.5 * np.sum(u_arr**2, axis=1)
    q_vol = float(np.sum(un * areas))
    area = float(np.sum(areas))
    ps_area = float(np.sum(p_arr * areas) / area * RHO)
    ps_flux = float(np.sum(p_arr * un * areas) / q_vol * RHO)
    pt_flux = float(np.sum(pt_arr * un * areas) / q_vol * RHO)
    return {"area_m2": area, "Q_m3s": q_vol, "ps_area_Pa": ps_area, "ps_flux_Pa": ps_flux, "pt_flux_Pa": pt_flux}


def dean_vortex_metrics(vtk_path, center, e_rad, e_stream):
    """Compute secondary peak, symmetry-plane inflow, and Dean vortex core coordinates."""
    reader = vtk.vtkPolyDataReader()
    reader.SetFileName(vtk_path)
    reader.Update()
    poly = reader.GetOutput()
    pts = vtk_to_numpy(poly.GetPoints().GetData())
    u = vtk_to_numpy(poly.GetPointData().GetArray("U"))

    c = np.array(center, dtype=float)
    er = np.array(e_rad, dtype=float); er /= np.linalg.norm(er)
    es = np.array(e_stream, dtype=float); es /= np.linalg.norm(es)
    ez = np.cross(es, er); ez /= np.linalg.norm(ez)  # spanwise (+z)

    rel = pts - c
    xr = rel @ er   # +xr = toward outer bend (extrados)
    xz = rel @ ez   # spanwise z
    rad = np.hypot(xr, xz)

    u_ax = u @ es
    u_r = u @ er
    u_z = u @ ez
    u_sec = np.hypot(u_r, u_z)

    mid = np.abs(xz) < 0.0015
    u_inflow_mid = float(np.max(np.abs(u_r[mid]))) / UB

    # Interpolate onto 121x121 uniform grid to locate symmetric Dean vortex core via vorticity
    ng = 121
    g1d = np.linspace(-R_PIPE, R_PIPE, ng)
    GX, GZ = np.meshgrid(g1d, g1d)
    mask_disk = np.hypot(GX, GZ) <= 0.88 * R_PIPE
    UR = griddata((xr, xz), u_r, (GX, GZ), method="linear", fill_value=0.0)
    UZ = griddata((xr, xz), u_z, (GX, GZ), method="linear", fill_value=0.0)
    ds = g1d[1] - g1d[0]
    dUZ_dx = np.gradient(UZ, ds, axis=1)
    dUR_dz = np.gradient(UR, ds, axis=0)
    vort_s = dUZ_dx - dUR_dz
    vort_upper = np.where(mask_disk & (GZ > 0.002), np.abs(vort_s), -1.0)
    iy, ix = np.unravel_index(np.argmax(vort_upper), vort_upper.shape)
    core_xr_norm = float(GX[iy, ix] / R_PIPE)
    core_xz_norm = float(GZ[iy, ix] / R_PIPE)

    return {
        "Usec_max_over_Ub": round(float(np.max(u_sec) / UB), 5),
        "Uax_max_over_Ub": round(float(np.max(u_ax) / UB), 5),
        "Uax_min_over_Ub": round(float(np.min(u_ax) / UB), 5),
        "Uinflow_mid_over_Ub": round(u_inflow_mid, 5),
        "vortex_core_r_over_R": round(core_xr_norm, 4),
        "vortex_core_z_over_R": round(core_xz_norm, 4),
    }


def main():
    summary = {"cases": {}, "empirical": {}, "gci": {}, "comparisons": {}}

    # Empirical references
    fD_pet = (0.790 * math.log(RE) - 1.64) ** (-2)
    fD_pre = 0.020479
    ratio = RC / R_PIPE
    alpha_ito = 0.95 + 17.2 * (ratio ** (-1.96))
    zeta_ito = 0.00241 * alpha_ito * 90.0 * (ratio ** 0.84) * (RE ** (-0.17))
    zeta_idel = 0.21 * (1.5 ** (-0.5)) + fD_pet * (math.pi / 2.0) * 1.5
    K_sys_ito = zeta_ito + 15.0 * fD_pet
    K_sys_idel = zeta_idel + 15.0 * fD_pet
    summary["empirical"] = {
        "Re": round(RE, 1),
        "De": round(RE * math.sqrt(D / (2.0 * RC)), 1),
        "q_dyn_Pa": round(Q_DYN, 4),
        "fD_Petukhov": round(fD_pet, 6),
        "fD_precursor_OF14": fD_pre,
        "Ito_1960_Ksys": round(K_sys_ito, 4),
        "Ito_1960_dP_Pa": round(K_sys_ito * Q_DYN, 2),
        "Idelchik_D6_1_Ksys": round(K_sys_idel, 4),
        "Idelchik_D6_1_dP_Pa": round(K_sys_idel * Q_DYN, 2),
    }

    stations = [
        ("theta45", (0.25 + RC * math.sin(math.pi / 4), RC * (1 - math.cos(math.pi / 4)), 0), (math.sin(math.pi / 4), -math.cos(math.pi / 4), 0), (math.cos(math.pi / 4), math.sin(math.pi / 4), 0)),
        ("theta90", (0.325, 0.075, 0), (1, 0, 0), (0, 1, 0)),
        ("out1D",   (0.325, 0.125, 0), (1, 0, 0), (0, 1, 0)),
        ("out2D",   (0.325, 0.175, 0), (1, 0, 0), (0, 1, 0)),
    ]

    for key, cname, t_surf, t_pp, label in CASES:
        cdir = f"/home/ahmed/90-deg-Pipe/cases/{cname}"
        mesh_info = parse_checkmesh(cdir)
        res_files = sorted(glob.glob(f"{cdir}/postProcessing/residuals*/{t_pp}/residuals.dat"))
        res_row = last_data_row(res_files[0])
        yp_row = last_data_row(f"{cdir}/postProcessing/yPlus1/{t_pp}/yPlus.dat")
        in_f = float(last_data_row(f"{cdir}/postProcessing/inletFlow/{t_pp}/surfaceFieldValue.dat")[-1])
        out_f = float(last_data_row(f"{cdir}/postProcessing/outletFlow/{t_pp}/surfaceFieldValue.dat")[-1])
        mass_err = abs(abs(in_f) - abs(out_f)) / abs(in_f) * 100.0

        sdir = f"{cdir}/postProcessing/surfaces/{t_surf}"
        inlet_st = read_polydata_stats(f"{sdir}/inletPatch.vtk", (1, 0, 0))
        outlet_st = read_polydata_stats(f"{sdir}/outletPatch.vtk", (0, 1, 0))
        dPs = inlet_st["ps_area_Pa"] - outlet_st["ps_area_Pa"]
        dPt = inlet_st["pt_flux_Pa"] - outlet_st["pt_flux_Pa"]

        dean = {}
        for st_name, ctr, er, es in stations:
            dean[st_name] = dean_vortex_metrics(f"{sdir}/{st_name}.vtk", ctr, er, es)

        summary["cases"][key] = {
            "label": label,
            "case_dir": cname,
            "time_step": t_surf,
            "mesh": mesh_info,
            "residuals_final": {
                "iter": int(float(res_row[0])),
                "p": float(res_row[1]),
                "Ux": float(res_row[2]),
                "Uy": float(res_row[3]),
                "Uz": float(res_row[4]),
                "k": float(res_row[5]),
                "omega": float(res_row[6]),
            },
            "yPlus": {
                "min": float(yp_row[2]),
                "max": float(yp_row[3]),
                "avg": float(yp_row[4]),
            },
            "mass_flow_in_m3s": abs(in_f),
            "mass_flow_out_m3s": abs(out_f),
            "mass_balance_err_pct": round(mass_err, 6),
            "dPs_area_Pa": round(dPs, 3),
            "dPt_flux_Pa": round(dPt, 3),
            "K_total_static": round(dPs / Q_DYN, 4),
            "K_total_flux": round(dPt / Q_DYN, 4),
            "K_bend_excess_plus_arc": round(dPt / Q_DYN - 15.0 * fD_pre, 4),
            "dean": dean,
        }

    # GCI between Medium & Fine O-grid (static & total dP)
    n_med = summary["cases"]["ogrid_med"]["mesh"]["cells"]
    n_fine = summary["cases"]["ogrid_fine"]["mesh"]["cells"]
    r21 = (n_fine / n_med) ** (1.0 / 3.0)
    p_ord = 2.0
    Fs = 1.25
    dPs_med = summary["cases"]["ogrid_med"]["dPs_area_Pa"]
    dPs_fine = summary["cases"]["ogrid_fine"]["dPs_area_Pa"]
    dPs_ext = (r21**p_ord * dPs_fine - dPs_med) / (r21**p_ord - 1.0)
    gci_s = Fs * abs(dPs_fine - dPs_med) / dPs_fine / (r21**p_ord - 1.0) * 100.0

    dPt_med = summary["cases"]["ogrid_med"]["dPt_flux_Pa"]
    dPt_fine = summary["cases"]["ogrid_fine"]["dPt_flux_Pa"]
    dPt_ext = (r21**p_ord * dPt_fine - dPt_med) / (r21**p_ord - 1.0)
    gci_t = Fs * abs(dPt_fine - dPt_med) / dPt_fine / (r21**p_ord - 1.0) * 100.0

    summary["gci"] = {
        "r21": round(r21, 4),
        "order_p": p_ord,
        "Fs": Fs,
        "dPs_extrapolated_Pa": round(dPs_ext, 3),
        "GCI_fine_dPs_pct": round(gci_s, 3),
        "dPt_extrapolated_Pa": round(dPt_ext, 3),
        "GCI_fine_dPt_pct": round(gci_t, 3),
    }

    # Pairwise comparisons against Fine O-grid and Idelchik D6-1
    idel_dP = summary["empirical"]["Idelchik_D6_1_dP_Pa"]
    for key in ["ogrid_med", "snappy_layers", "ogrid_fine"]:
        c = summary["cases"][key]
        summary["comparisons"][key] = {
            "dPs_vs_Fine_pct": round((c["dPs_area_Pa"] - dPs_fine) / dPs_fine * 100.0, 2),
            "dPs_vs_Med_pct": round((c["dPs_area_Pa"] - dPs_med) / dPs_med * 100.0, 2),
            "dPs_vs_Idelchik_pct": round((c["dPs_area_Pa"] - idel_dP) / idel_dP * 100.0, 2),
            "dPt_vs_Idelchik_pct": round((c["dPt_flux_Pa"] - idel_dP) / idel_dP * 100.0, 2),
            "Dean_theta45_Usec_vs_Fine_pct": round((c["dean"]["theta45"]["Usec_max_over_Ub"] - summary["cases"]["ogrid_fine"]["dean"]["theta45"]["Usec_max_over_Ub"]) / summary["cases"]["ogrid_fine"]["dean"]["theta45"]["Usec_max_over_Ub"] * 100.0, 2),
            "Dean_out1D_Usec_vs_Fine_pct": round((c["dean"]["out1D"]["Usec_max_over_Ub"] - summary["cases"]["ogrid_fine"]["dean"]["out1D"]["Usec_max_over_Ub"]) / summary["cases"]["ogrid_fine"]["dean"]["out1D"]["Usec_max_over_Ub"] * 100.0, 2),
            "Dean_theta90_inflow_vs_Fine_pct": round((c["dean"]["theta90"]["Uinflow_mid_over_Ub"] - summary["cases"]["ogrid_fine"]["dean"]["theta90"]["Uinflow_mid_over_Ub"]) / summary["cases"]["ogrid_fine"]["dean"]["theta90"]["Uinflow_mid_over_Ub"] * 100.0, 2),
        }

    out_path = "/home/ahmed/90-deg-Pipe/deliverables/vv_summary.json"
    with open(out_path, "w") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
