#!/usr/bin/env python3
"""Render publication-quality 300-DPI PNG deliverables from OpenFOAM 14 VTK & V&V data."""
import csv
import json
import math
import os
import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy
from scipy.interpolate import griddata

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle, Rectangle

DELIV = "/home/ahmed/90-deg-Pipe/deliverables"
UB = 1.004
R_PIPE = 0.025
RC = 0.075


def read_vtk_polydata(path):
    r = vtk.vtkPolyDataReader()
    r.SetFileName(path)
    r.Update()
    return r.GetOutput()


def polydata_to_triangles(poly):
    tri = vtk.vtkTriangleFilter()
    tri.SetInputData(poly)
    tri.Update()
    tpoly = tri.GetOutput()
    pts = vtk_to_numpy(tpoly.GetPoints().GetData())
    u = vtk_to_numpy(tpoly.GetPointData().GetArray("U"))
    n_cells = tpoly.GetNumberOfCells()
    tris = np.empty((n_cells, 3), dtype=np.int32)
    for i in range(n_cells):
        c = tpoly.GetCell(i)
        tris[i, 0] = c.GetPointId(0)
        tris[i, 1] = c.GetPointId(1)
        tris[i, 2] = c.GetPointId(2)
    return pts, tris, u


def polydata_edges(poly):
    """Extract unique 3D edges from vtkPolyData cells."""
    pts = vtk_to_numpy(poly.GetPoints().GetData())
    edge_set = set()
    n_cells = poly.GetNumberOfCells()
    for i in range(n_cells):
        c = poly.GetCell(i)
        n_p = c.GetNumberOfPoints()
        ids = [c.GetPointId(k) for k in range(n_p)]
        for k in range(n_p):
            a, b = ids[k], ids[(k + 1) % n_p]
            if a != b:
                edge_set.add((a, b) if a < b else (b, a))
    edges = np.array(list(edge_set), dtype=np.int32)
    return pts, edges


def project_section(pts, u, center, e_rad, e_stream):
    c = np.array(center, dtype=float)
    er = np.array(e_rad, dtype=float); er /= np.linalg.norm(er)
    es = np.array(e_stream, dtype=float); es /= np.linalg.norm(es)
    ez = np.cross(es, er); ez /= np.linalg.norm(ez)
    rel = pts - c
    xr = rel @ er
    xz = rel @ ez
    u_ax = u @ es
    u_r = u @ er
    u_z = u @ ez
    return xr, xz, u_ax, u_r, u_z


def make_centerline_and_dean_plot():
    sdir_fine = "/home/ahmed/90-deg-Pipe/cases/01b_blockMesh_Ogrid_Fine/postProcessing/surfaces/2000"
    poly_mid = read_vtk_polydata(f"{sdir_fine}/midplane_z0.vtk")
    pts, tris, u = polydata_to_triangles(poly_mid)
    umag = np.linalg.norm(u, axis=1)

    fig = plt.figure(figsize=(13.5, 6.4), dpi=300)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.35, 1.0], wspace=0.26, hspace=0.34, left=0.06, right=0.96, top=0.89, bottom=0.09)

    ax_main = fig.add_subplot(gs[:, 0])
    triang = mtri.Triangulation(pts[:, 0] * 1000.0, pts[:, 1] * 1000.0, tris)
    levels = np.linspace(0.0, 1.35, 45)
    tcf = ax_main.tricontourf(triang, umag, levels=levels, cmap="turbo", extend="max")
    cbar = fig.colorbar(tcf, ax=ax_main, fraction=0.042, pad=0.03)
    cbar.set_label(r"Velocity Magnitude $|U|$ [m/s]  ($U_b = 1.004\ \mathrm{m/s}$)", fontsize=10, fontweight="bold")

    # Pipe wall boundary outlines (in mm)
    th = np.linspace(0, np.pi / 2, 120)
    ax_main.plot([0, 250], [25, 25], "k-", lw=1.2)
    ax_main.plot([0, 250], [-25, -25], "k-", lw=1.2)
    ax_main.plot(250 + 50 * np.sin(th), 75 - 50 * np.cos(th), "k-", lw=1.2)
    ax_main.plot(250 + 100 * np.sin(th), 75 - 100 * np.cos(th), "k-", lw=1.2)
    ax_main.plot([300, 300], [75, 575], "k-", lw=1.2)
    ax_main.plot([350, 350], [75, 575], "k-", lw=1.2)

    # Cut plane markers
    # theta=45
    x45_in = 250 + 50 * math.sin(math.pi / 4); y45_in = 75 - 50 * math.cos(math.pi / 4)
    x45_out = 250 + 100 * math.sin(math.pi / 4); y45_out = 75 - 100 * math.cos(math.pi / 4)
    ax_main.plot([x45_in, x45_out], [y45_in, y45_out], "w--", lw=1.2)
    ax_main.text(x45_out + 6, y45_out - 8, r"$\theta=45^\circ$", color="k", fontsize=9, fontweight="bold")
    # theta=90
    ax_main.plot([300, 350], [75, 75], "w--", lw=1.3)
    ax_main.text(355, 72, r"$\theta=90^\circ$", color="k", fontsize=9, fontweight="bold")
    # 1D downstream
    ax_main.plot([300, 350], [125, 125], "w--", lw=1.3)
    ax_main.text(355, 122, r"$1D$", color="k", fontsize=9, fontweight="bold")

    # Callout annotations
    ax_main.annotate("Fully-developed\ninlet ($5D$)", xy=(80, 0), xytext=(25, 125),
                     arrowprops=dict(arrowstyle="->", color="k", lw=1.0),
                     fontsize=8.5, fontweight="bold", ha="left",
                     bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="0.4", alpha=0.9))
    ax_main.annotate("Inner-bend\nseparation\nbubble", xy=(296, 85), xytext=(155, 195),
                     arrowprops=dict(arrowstyle="->", color="k", lw=1.0),
                     fontsize=8.5, fontweight="bold", ha="center",
                     bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="0.4", alpha=0.9))
    ax_main.annotate("Outer-bend\nacceleration\n($1.28\\,U_b$)", xy=(335, 30), xytext=(175, -80),
                     arrowprops=dict(arrowstyle="->", color="k", lw=1.0),
                     fontsize=8.5, fontweight="bold", ha="center",
                     bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="0.4", alpha=0.9))

    ax_main.set_aspect("equal")
    ax_main.set_xlim(-15, 445)
    ax_main.set_ylim(-100, 585)
    ax_main.set_xlabel("x [mm]", fontsize=10, fontweight="bold")
    ax_main.set_ylabel("y [mm]", fontsize=10, fontweight="bold")
    ax_main.set_title("Midplane ($z = 0$) Velocity Magnitude Contour", fontsize=11, fontweight="bold", pad=8)
    ax_main.grid(True, ls=":", alpha=0.35)

    # Right panels: Dean vortices at theta=90 and 1D downstream
    panels = [
        (fig.add_subplot(gs[0, 1]), f"{sdir_fine}/theta90.vtk", (0.325, 0.075, 0), r"Dean Vortex Pair at $\theta = 90^\circ$ (Bend Exit)"),
        (fig.add_subplot(gs[1, 1]), f"{sdir_fine}/out1D.vtk",   (0.325, 0.125, 0), r"Dean Vortex Pair at $1D$ Downstream"),
    ]
    ng = 121
    g1d = np.linspace(-R_PIPE * 1000.0, R_PIPE * 1000.0, ng)
    GX, GZ = np.meshgrid(g1d, g1d)
    mask_out = np.hypot(GX, GZ) > (R_PIPE * 1000.0 - 0.15)

    for ax, vpath, ctr, title in panels:
        poly = read_vtk_polydata(vpath)
        pts_s, _, u_s = polydata_to_triangles(poly)
        xr, xz, u_ax, u_r, u_z = project_section(pts_s, u_s, ctr, (1, 0, 0), (0, 1, 0))
        xr_mm, xz_mm = xr * 1000.0, xz * 1000.0

        UAX = griddata((xr_mm, xz_mm), u_ax / UB, (GX, GZ), method="linear", fill_value=0.0)
        UR = griddata((xr_mm, xz_mm), u_r / UB, (GX, GZ), method="linear", fill_value=0.0)
        UZ = griddata((xr_mm, xz_mm), u_z / UB, (GX, GZ), method="linear", fill_value=0.0)

        UAX_m = np.ma.masked_where(mask_out, UAX)
        UR_m = np.ma.masked_where(mask_out, UR)
        UZ_m = np.ma.masked_where(mask_out, UZ)

        cf = ax.contourf(GX, GZ, UAX_m, levels=np.linspace(-0.4, 1.3, 35), cmap="coolwarm", extend="both")
        cb = fig.colorbar(cf, ax=ax, fraction=0.046, pad=0.03)
        cb.set_label(r"$U_{\mathrm{ax}} / U_b$", fontsize=9, fontweight="bold")

        ax.streamplot(g1d, g1d, UR_m, UZ_m, color="k", linewidth=0.85, density=1.35, arrowsize=0.95)
        ax.add_patch(Circle((0, 0), 25.0, fill=False, ec="k", lw=1.4))
        ax.set_aspect("equal")
        ax.set_xlim(-27.5, 27.5)
        ax.set_ylim(-27.5, 27.5)
        ax.set_xlabel("Inner (-25)  ←  $r_{\\mathrm{bend}}$ [mm]  →  Outer (+25)", fontsize=8.5, fontweight="bold")
        ax.set_ylabel("$z$ [mm]", fontsize=9, fontweight="bold")
        ax.set_title(title, fontsize=10.5, fontweight="bold", pad=6)

    fig.suptitle("OpenFOAM 14 (k-ω SST, Re = 50,000, Water): 3D 90° Pipe Bend Flow & Dean Vortices",
                 fontsize=13, fontweight="bold", y=0.965)
    out = f"{DELIV}/centerline_velocity_contour.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("Saved", out)


def make_mesh_cross_section_plot():
    med_vtk = "/home/ahmed/90-deg-Pipe/cases/01_blockMesh_Ogrid/postProcessing/surfaces/701/theta45.vtk"
    snap_vtk = "/home/ahmed/90-deg-Pipe/cases/02_snappyHexMesh_layers/postProcessing/surfaces/1200/theta45.vtk"

    ctr45 = (0.25 + RC * math.sin(math.pi / 4), RC * (1.0 - math.cos(math.pi / 4)), 0.0)
    er45 = (math.sin(math.pi / 4), -math.cos(math.pi / 4), 0.0)
    es45 = (math.cos(math.pi / 4), math.sin(math.pi / 4), 0.0)

    fig, axes = plt.subplots(2, 2, figsize=(11.5, 10.2), dpi=300,
                             gridspec_kw={"height_ratios": [1.3, 1.0], "hspace": 0.25, "wspace": 0.22})

    cases_meta = [
        (0, med_vtk, "Structured blockMesh 5-Block O-Grid\n(420,224 Hex Cells, Max Non-Orth 22.4°)"),
        (1, snap_vtk, "FreeCAD CAD → snappyHexMesh + 16 Layers\n(1,573,108 Cells, 100% Wall Layer Coverage)"),
    ]

    for col, vpath, title in cases_meta:
        poly = read_vtk_polydata(vpath)
        pts, edges = polydata_edges(poly)
        xr, xz, _, _, _ = project_section(pts, np.zeros_like(pts), ctr45, er45, es45)
        xr_mm = xr * 1000.0
        xz_mm = xz * 1000.0
        segs = np.stack([np.column_stack([xr_mm[edges[:, 0]], xz_mm[edges[:, 0]]]),
                         np.column_stack([xr_mm[edges[:, 1]], xz_mm[edges[:, 1]]])], axis=1)

        # Full cross-section
        ax_top = axes[0, col]
        lc = LineCollection(segs, colors="#1f3b5c", linewidths=0.35, alpha=0.85)
        ax_top.add_collection(lc)
        ax_top.add_patch(Circle((0, 0), 25.0, fill=False, ec="k", lw=1.2))
        # Highlight zoom box on extrados wall
        zoom_x0, zoom_x1 = 21.8, 25.15
        zoom_z0, zoom_z1 = -1.6, 1.6
        ax_top.add_patch(Rectangle((zoom_x0, zoom_z0), zoom_x1 - zoom_x0, zoom_z1 - zoom_z0,
                                   fill=False, ec="#d62728", lw=1.5, ls="-"))
        ax_top.set_aspect("equal")
        ax_top.set_xlim(-26.8, 26.8)
        ax_top.set_ylim(-26.8, 26.8)
        ax_top.set_xlabel(r"$r_{\mathrm{bend}}$ [mm] (Inner $\leftarrow$ $\rightarrow$ Outer)", fontsize=9.5, fontweight="bold")
        ax_top.set_ylabel("$z$ [mm]", fontsize=9.5, fontweight="bold")
        ax_top.set_title(title, fontsize=10.5, fontweight="bold", pad=8)

        # Zoomed wall BL view
        ax_bot = axes[1, col]
        in_box = ((segs[:, 0, 0] >= zoom_x0 - 0.5) & (segs[:, 0, 0] <= zoom_x1 + 0.5) &
                  (segs[:, 0, 1] >= zoom_z0 - 0.5) & (segs[:, 0, 1] <= zoom_z1 + 0.5))
        lc_z = LineCollection(segs[in_box], colors="#1f3b5c", linewidths=0.65, alpha=0.9)
        ax_bot.add_collection(lc_z)
        ax_bot.add_patch(Circle((0, 0), 25.0, fill=False, ec="#d62728", lw=1.5))
        ax_bot.set_aspect("equal")
        ax_bot.set_xlim(zoom_x0, zoom_x1)
        ax_bot.set_ylim(zoom_z0, zoom_z1)
        ax_bot.set_xlabel(r"$r_{\mathrm{bend}}$ [mm] (Wall at $25.00\ \mathrm{mm}$)", fontsize=9.5, fontweight="bold")
        ax_bot.set_ylabel("$z$ [mm]", fontsize=9.5, fontweight="bold")
        yplus_txt = r"$\Delta y_1 = 18\ \mu\mathrm{m},\ y^+_{\max} = 0.76 < 1$"
        ax_bot.set_title(f"Zoomed Wall BL ({yplus_txt})", fontsize=9.8, fontweight="bold", pad=6)

    fig.suptitle(r"Cross-Section Mesh Comparison at Bend Midplane ($\theta = 45^\circ$): $y^+ < 1$ Wall-Resolved Meshes",
                 fontsize=12.5, fontweight="bold", y=0.96)
    fig.subplots_adjust(top=0.90, bottom=0.07, left=0.08, right=0.96)
    out = f"{DELIV}/mesh_cross_section.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("Saved", out)


def make_vv_and_scaling_plot():
    timings = json.load(open(f"{DELIV}/timings.json"))
    scaling = timings["scaling_200iter"]

    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.8), dpi=300)

    # Panel (a): Residual convergence history for Medium O-grid
    ax = axes[0]
    res_path = "/home/ahmed/90-deg-Pipe/cases/01_blockMesh_Ogrid/postProcessing/residuals(p,U,k,omega)/0/residuals.dat"
    rows = np.loadtxt((l for l in open(res_path) if not l.startswith("#") and "N/A" not in l))
    iters = rows[:, 0]
    labels = [("p", 1, "#d62728"), ("Ux", 2, "#1f77b4"), ("Uy", 3, "#2ca02c"), ("Uz", 4, "#9467bd"), ("k", 5, "#ff7f0e"), (r"$\omega$", 6, "#8c564b")]
    for lbl, idx, col in labels:
        ax.semilogy(iters, np.maximum(rows[:, idx], 1e-12), label=lbl, color=col, lw=1.4)
    ax.axhline(1e-5, color="k", ls="--", lw=1.1, label="Gate ($10^{-5}$)")
    ax.set_xlabel("SIMPLE Iteration", fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Scaled Initial Residual", fontsize=9.5, fontweight="bold")
    ax.set_title("(a) Residual Convergence (O-Grid Med)", fontsize=10.5, fontweight="bold")
    ax.set_ylim(1e-9, 2.0)
    ax.grid(True, which="both", ls=":", alpha=0.4)
    ax.legend(fontsize=8, ncol=2, loc="upper right")

    # Panel (b): theta=90 radial & axial velocity profile comparison across all 3 meshes
    ax = axes[1]
    profiles = [
        ("01_blockMesh_Ogrid", "701", "blockMesh Med (420k)", "#1f77b4", "-"),
        ("01b_blockMesh_Ogrid_Fine", "2000", "blockMesh Fine (1.14M)", "#000000", "--"),
        ("02_snappyHexMesh_layers", "1200", "snappyHexMesh + Layers (1.57M)", "#d62728", "-."),
    ]
    for cname, t, lbl, col, ls in profiles:
        p = f"/home/ahmed/90-deg-Pipe/cases/{cname}/postProcessing/surfaces/{t}/theta90.vtk"
        poly = read_vtk_polydata(p)
        pts = vtk_to_numpy(poly.GetPoints().GetData())
        u = vtk_to_numpy(poly.GetPointData().GetArray("U"))
        xr = (pts[:, 0] - 0.325) / R_PIPE
        xz = pts[:, 2] / R_PIPE
        # Sample along z=0 line from r/R = -1 (intrados) to +1 (extrados)
        r_line = np.linspace(-0.99, 0.99, 120)
        uax_line = griddata((xr, xz), u[:, 1] / UB, (r_line, np.zeros_like(r_line)), method="linear")
        ax.plot(r_line, uax_line, label=lbl, color=col, ls=ls, lw=1.6)
    star_csv = "/home/ahmed/90-deg-Pipe/starccm/results/theta90_centerline_starccm.csv"
    if os.path.isfile(star_csv):
        with open(star_csv) as fh:
            rows_st = list(csv.DictReader(fh))
        r_st = np.array([(float(r["X (m)"]) - 0.325) / R_PIPE for r in rows_st])
        u_st = np.array([float(r["Velocity[j] (m/s)"]) / UB for r in rows_st])
        idx_st = np.argsort(r_st)
        ax.plot(r_st[idx_st], u_st[idx_st], label="STAR-CCM+ Polyhedral (1.47M)", color="#2ca02c", ls="-", lw=1.7)
    ax.axhline(0, color="0.5", lw=0.8)
    ax.set_ylim(-0.48, 1.58)
    ax.set_xlabel(r"Normalized Radial Position $r_{\mathrm{bend}}/R$ (-1 Inner, +1 Outer)", fontsize=9.5, fontweight="bold")
    ax.set_ylabel(r"Normalized Axial Velocity $U_y / U_b$", fontsize=9.5, fontweight="bold")
    ax.set_title(r"(b) $\theta = 90^\circ$ Centerline Velocity V&V", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls=":", alpha=0.4)
    ax.legend(fontsize=8, loc="upper left")

    # Panel (c): Zero-license parallel scaling speedup
    ax = axes[2]
    cores = [s["cores"] for s in scaling]
    speedups = [s["speedup"] for s in scaling]
    effs = [s["efficiency_pct"] for s in scaling]
    ax.plot([1, 16], [1, 16], "k--", lw=1.1, label="Ideal Linear Scaling")
    ax.plot(cores, speedups, "o-", color="#2ca02c", lw=2.0, ms=7, label="Measured OpenFOAM 14 (Ryzen 9 7900X)")
    for c, sp, ef in zip(cores, speedups, effs):
        ax.annotate(f"{sp:.1f}x\n({ef:.0f}%)", xy=(c, sp), xytext=(0, 8),
                    textcoords="offset points", ha="center", fontsize=7.8, fontweight="bold")
    ax.set_xlabel("CPU Cores / MPI Ranks (Zero License Cost)", fontsize=9.5, fontweight="bold")
    ax.set_ylabel(r"Parallel Speedup $T_1 / T_N$", fontsize=9.5, fontweight="bold")
    ax.set_title("(c) Zero-License Parallel Scaling (420k Cells)", fontsize=10.5, fontweight="bold")
    ax.set_xlim(0, 17.5)
    ax.set_ylim(0, 17.5)
    ax.set_xticks([1, 4, 8, 12, 16])
    ax.grid(True, ls=":", alpha=0.4)
    ax.legend(fontsize=8, loc="upper left")

    fig.suptitle("OpenFOAM 14 Verification, Validation & Zero-License Parallel Scaling (Re = 50,000, Water)",
                 fontsize=12.5, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.93])
    out = f"{DELIV}/vv_residuals_and_scaling.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("Saved", out)


if __name__ == "__main__":
    make_centerline_and_dean_plot()
    make_mesh_cross_section_plot()
    make_vv_and_scaling_plot()
