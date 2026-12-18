#!/usr/bin/env python3
"""Render head-to-head OpenFOAM 14 vs Simcenter STAR-CCM+ 21.02 comparison dashboard (300 DPI)."""
import csv
import json
import os
import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy
from scipy.interpolate import griddata

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DELIV = "/home/ahmed/90-deg-Pipe/deliverables"
STAR_RES = "/home/ahmed/90-deg-Pipe/starccm/results"
RHO = 998.2
UB = 1.004
R_PIPE = 0.025


def load_of_theta90_line(cname, t):
    p = f"/home/ahmed/90-deg-Pipe/cases/{cname}/postProcessing/surfaces/{t}/theta90.vtk"
    r = vtk.vtkPolyDataReader()
    r.SetFileName(p)
    r.Update()
    poly = r.GetOutput()
    pts = vtk_to_numpy(poly.GetPoints().GetData())
    u = vtk_to_numpy(poly.GetPointData().GetArray("U"))
    pr = vtk_to_numpy(poly.GetPointData().GetArray("p")) * RHO
    xr = (pts[:, 0] - 0.325) / R_PIPE
    xz = pts[:, 2] / R_PIPE
    r_line = np.linspace(-0.99, 0.99, 160)
    zeros = np.zeros_like(r_line)
    uy_norm = griddata((xr, xz), u[:, 1] / UB, (r_line, zeros), method="linear")
    p_pa = griddata((xr, xz), pr, (r_line, zeros), method="linear")
    return r_line, uy_norm, p_pa


def load_star_theta90_line():
    with open(f"{STAR_RES}/theta90_centerline_starccm.csv") as fh:
        rows = list(csv.DictReader(fh))
    r_st = np.array([(float(r["X (m)"]) - 0.325) / R_PIPE for r in rows])
    uy_norm = np.array([float(r["Velocity[j] (m/s)"]) / UB for r in rows])
    p_pa = np.array([float(r["Static Pressure (Pa)"]) for r in rows])
    idx = np.argsort(r_st)
    return r_st[idx], uy_norm[idx], p_pa[idx]


def main():
    vv = json.load(open(f"{DELIV}/vv_summary.json"))
    timings = json.load(open(f"{DELIV}/timings.json"))
    with open(f"{STAR_RES}/starccm_results_summary.csv") as fh:
        star_sum = list(csv.DictReader(fh))[0]
    with open(f"{STAR_RES}/starccm_timings.csv") as fh:
        star_t = {r["stage"]: float(r["wall_sec"]) for r in csv.DictReader(fh)}

    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.6), dpi=300)

    of_cases = [
        ("01_blockMesh_Ogrid", "701", "OF14 blockMesh Med (420k)", "#1f77b4", "-"),
        ("01b_blockMesh_Ogrid_Fine", "2000", "OF14 blockMesh Fine (1.14M)", "#000000", "--"),
        ("02_snappyHexMesh_layers", "1200", "OF14 snappyHexMesh + 16L (1.57M)", "#d62728", "-."),
    ]
    r_st, u_st, p_st = load_star_theta90_line()

    # (a) Axial Velocity Overlay at theta=90 deg
    ax = axes[0, 0]
    for cname, t, lbl, col, ls in of_cases:
        rl, ul, _ = load_of_theta90_line(cname, t)
        ax.plot(rl, ul, label=lbl, color=col, ls=ls, lw=1.7)
    ax.plot(r_st, u_st, label="STAR-CCM+ Polyhedral + 16L (1.47M)", color="#2ca02c", ls="-", lw=2.0)
    ax.axhline(0.0, color="0.5", lw=0.8)
    ax.set_ylim(-0.48, 1.58)
    ax.set_xlabel(r"Normalized Radial Position $r_{\mathrm{bend}}/R$ (-1 Inner, +1 Outer)", fontsize=9.5, fontweight="bold")
    ax.set_ylabel(r"Axial Velocity $U_y / U_b$", fontsize=9.5, fontweight="bold")
    ax.set_title(r"(a) $\theta = 90^\circ$ Axial Velocity Profile (Inner Separation & Core)", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls=":", alpha=0.4)
    ax.legend(fontsize=8.2, loc="upper left")

    # (b) Static Pressure Overlay at theta=90 deg
    ax = axes[0, 1]
    for cname, t, lbl, col, ls in of_cases:
        rl, _, pl = load_of_theta90_line(cname, t)
        ax.plot(rl, pl, label=lbl, color=col, ls=ls, lw=1.7)
    ax.plot(r_st, p_st, label="STAR-CCM+ Polyhedral + 16L (1.47M)", color="#2ca02c", ls="-", lw=2.0)
    ax.axhline(0.0, color="0.5", lw=0.8)
    ax.set_xlabel(r"Normalized Radial Position $r_{\mathrm{bend}}/R$ (-1 Inner, +1 Outer)", fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Static Pressure $p$ [Pa]", fontsize=9.5, fontweight="bold")
    ax.set_title(r"(b) $\theta = 90^\circ$ Radial Pressure Gradient (Dean Imbalance)", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls=":", alpha=0.4)
    ax.legend(fontsize=8.2, loc="upper left")

    # (c) Total Pressure Drop & Dean Vortex Secondary Peak
    ax = axes[1, 0]
    labels = ["OF14\nblockMesh\nMed (420k)", "OF14\nsnappyHexMesh\n+16L (1.57M)", "OF14\nblockMesh\nFine (1.14M)", "STAR-CCM+\nPolyhedral\n+16L (1.47M)"]
    dpt_vals = [
        vv["cases"]["ogrid_med"]["dPt_flux_Pa"],
        vv["cases"]["snappy_layers"]["dPt_flux_Pa"],
        vv["cases"]["ogrid_fine"]["dPt_flux_Pa"],
        float(star_sum["dP_total_Pa"]),
    ]
    dean_1d = [
        vv["cases"]["ogrid_med"]["dean"]["out1D"]["Usec_max_over_Ub"],
        vv["cases"]["snappy_layers"]["dean"]["out1D"]["Usec_max_over_Ub"],
        vv["cases"]["ogrid_fine"]["dean"]["out1D"]["Usec_max_over_Ub"],
        float(star_sum["Usec_out1D_Ub"]),
    ]
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax.bar(x - w / 2, dpt_vals, width=w, color=["#1f77b4", "#d62728", "#444444", "#2ca02c"], alpha=0.9, label=r"Total $\Delta P_t$ [Pa]")
    ax.axhline(269.26, color="#ff7f0e", ls="--", lw=1.4, label="Idelchik D6-1 (269.26 Pa)")
    ax.set_ylim(0, 370)
    ax.set_ylabel(r"Total Pressure Drop $\Delta P_t$ [Pa]", fontsize=9.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.5, fontweight="bold")
    ax.set_title(r"(c) System $\Delta P_t$ vs Idelchik & $1D$ Dean Vortex Peak", fontsize=10.5, fontweight="bold")
    ax.grid(True, axis="y", ls=":", alpha=0.4)

    ax2 = ax.twinx()
    b2 = ax2.bar(x + w / 2, dean_1d, width=w, color="#9467bd", alpha=0.75, label=r"$1D$ Dean $U_{\mathrm{sec,max}}/U_b$")
    ax2.set_ylim(0, 0.82)
    ax2.set_ylabel(r"$1D$ Dean $U_{\mathrm{sec,max}} / U_b$", fontsize=9.5, fontweight="bold", color="#6b3fa0")

    for rect, v in zip(b1, dpt_vals):
        ax.text(rect.get_x() + rect.get_width() / 2, v + 4, f"{v:.1f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    for rect, v in zip(b2, dean_1d):
        ax2.text(rect.get_x() + rect.get_width() / 2, v + 0.012, f"{v:.3f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#6b3fa0")

    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8.0, loc="upper right")

    # (d) Setup Time & Solve Wall-Clock Runtime (Minutes)
    ax = axes[1, 1]
    setup_s = [
        timings["ogrid_med_mesh_sec"],
        timings["cad_freecad_wall_sec"] + timings["snappy_mesh_12c_sec"],
        timings["ogrid_fine_mesh_sec"],
        timings["cad_freecad_wall_sec"] + star_t["step01_geometry_sec"] + star_t["step02_polyhedral_mesh_sec"],
    ]
    solve_min = [
        timings["ogrid_med_solve_12c_sec"] / 60.0,
        timings["snappy_solve_12c_sec"] / 60.0,
        timings["ogrid_fine_solve_12c_total_sec"] / 60.0,
        float(star_sum["solve_wall_sec"]) / 60.0,
    ]
    b_solve = ax.bar(x, solve_min, width=0.52, color=["#1f77b4", "#d62728", "#444444", "#2ca02c"], alpha=0.9)
    for rect, sm, ss in zip(b_solve, solve_min, setup_s):
        ax.text(rect.get_x() + rect.get_width() / 2, sm + 1.2,
                f"{sm:.1f} min\n(mesh {ss:.1f} s)", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax.set_ylim(0, 78)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.5, fontweight="bold")
    ax.set_ylabel("Solver Wall-Clock Runtime [min]", fontsize=9.5, fontweight="bold")
    ax.set_title("(d) CAD/Mesh Setup & Solve Runtime (12 Cores)", fontsize=10.5, fontweight="bold")
    ax.grid(True, axis="y", ls=":", alpha=0.4)

    fig.suptitle("OpenFOAM 14 vs Simcenter STAR-CCM+ 21.02: 3D 90° Pipe Bend V&V Benchmark (Re = 50,000, y+ < 1)",
                 fontsize=13, fontweight="bold", y=0.975)
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.945])
    out = f"{DELIV}/openfoam_vs_starccm_comparison.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("Saved", out)


if __name__ == "__main__":
    main()
