# OpenFOAM 14 vs Simcenter STAR-CCM+ 21.02 — 3D 90° Pipe Bend V&V Benchmark

Head-to-head, apples-to-apples CFD benchmark comparing **OpenFOAM 14** (structured 5-block `blockMesh` O-grid & automated `snappyHexMesh` + layers) against **Simcenter STAR-CCM+ 21.02.008-R8** (Polyhedral + 16 prism layers) on the exact same geometry, Water 20 °C properties, $Re = 50{,}000$ fully-developed precursor inlet profile, $k\text{-}\omega\text{ SST}$ turbulence model, and wall-resolved $y^+_{\max} < 1$ target.

![OpenFOAM 14 vs Simcenter STAR-CCM+ 21.02 Comparison](deliverables/openfoam_vs_starccm_comparison.png)

---

## Technical Setup (Identical Across Both Solvers)

- **Geometry:** 3D 90° circular pipe bend ($D = 0.05\text{ m}$, $R/D = 1.5$, $R_c = 0.075\text{ m}$, $5D$ inlet, $10D$ outlet), shared FreeCAD watertight CAD (`cad/pipeBend.stl` / `cad/pipeBend.step`)
- **Fluid & Flow Regime:** Water at 20 °C ($\rho = 998.2\text{ kg/m}^3$, $\nu = 1.004 \times 10^{-6}\text{ m}^2/\text{s}$, $\mu = 1.0021928 \times 10^{-3}\text{ Pa}\cdot\text{s}$, $U_b = 1.004\text{ m/s}$, $Re = 50{,}000$, $De = 28{,}868$)
- **Inlet Boundary Condition:** Exact 61-point radial $(U_x(r), k(r), \omega(r))$ profile from a 2D axisymmetric $60D$ precursor pipe (`cases/00_precursor_pipe`, $f_D = 0.02048$, $-2.28\%$ vs Petukhov)
- **Wall Resolution & Discretization:** $\Delta y_1 = 15\text{–}18\ \mu\text{m}$ ($y^+_{\max} < 1$), steady RANS $k\text{-}\omega\text{ SST}$, 2nd-order upwind convection
- **Empirical Reference:** Idelchik Diagram 6-1 smooth 90° bend + $15D$ straight pipe ($\Delta P_{\text{Idelchik}} = 269.26\text{ Pa}$, $K_{\text{sys}} = 0.5352$; Ito 1960 $\Delta P_{\text{Ito}} = 286.76\text{ Pa}$)

---

## 4-Row Head-to-Head Comparison Table

| Metric | OpenFOAM 14 `blockMesh` O-Grid (Medium) | OpenFOAM 14 `snappyHexMesh` + 16 Layers | OpenFOAM 14 `blockMesh` O-Grid (Fine, GCI Ref) | Simcenter STAR-CCM+ 21.02 Polyhedral + 16 Layers |
| :--- | :---: | :---: | :---: | :---: |
| **1. CAD / Mesh Setup Time** | **2.12 s** (`blockMesh`) | **49.52 s** (1.18 s CAD + 48.34 s mesh) | **6.37 s** (`blockMesh`) | **106.87 s** (1.18 s CAD + 0.45 s import + 105.24 s mesh) |
| **2. Cell Count** | **420,224** (100% hex) | **1,573,108** (100% BL coverage) | **1,144,800** (100% hex) | **1,472,673** (Polyhedral + 16 prism layers) |
| **3. $\Delta P$ Error (%)** | **-0.40%** ($\Delta P_t = 268.20\text{ Pa}$ vs Idelchik)<br>*(static $\Delta P_s = 261.32\text{ Pa}$)* | **-1.30%** ($\Delta P_t = 265.75\text{ Pa}$ vs Idelchik)<br>*(static $\Delta P_s = 258.43\text{ Pa}$)* | **-0.94%** ($\Delta P_s = 266.72\text{ Pa}$ vs Idelchik)<br>*(total $\Delta P_t = 275.66\text{ Pa}$, +2.38%; GCI = 2.67%)* | **-4.34%** ($\Delta P_t = 257.57\text{ Pa}$ vs Idelchik)<br>*(static $\Delta P_s = 252.06\text{ Pa}$, -3.08% vs `snappyHexMesh`)* |
| **4. Wall-Clock Runtime** | **440.2 s (7.3 min)** *(12 cores)* | **2,674.2 s (44.6 min)** *(12 cores)* | **3,887.7 s (64.8 min)** *(12 cores)* | **885.6 s (14.8 min)** *(856 iters, all residuals `< 1e-5`)* |

### Verification & Validation Summary
- **Wall $y^+$ (`avg / max`):** OF14 Med `0.47 / 0.76` · OF14 snappy `0.51 / 0.76` · OF14 Fine `0.39 / 0.63` · STAR-CCM+ Poly `0.49 / 0.76` — **all `< 1.0`**
- **Mass Balance Error:** OF14 Med `0.000006%` · OF14 snappy `0.000001%` · OF14 Fine `0.000000%` · STAR-CCM+ Poly `0.000018%` — **all `<< 0.1%`**
- **Dean Vortex Secondary Peak ($U_{\text{sec,max}}/U_b$ at $1D$ downstream):** OF14 Fine `0.517` · OF14 snappy `0.517` · STAR-CCM+ Poly `0.510` (**1.3% agreement**)
- **Zero-License OpenFOAM Scaling (`420,224` hex cells, 200 iters):** `1.00×` (1 core, `988.3 s`) → `5.16×` (4 cores, `191.5 s`, `129%` L3 cache efficiency) → **`9.20×` (8 cores, `107.5 s`, `115%` efficiency)** → `6.06×` (12 cores, `163.0 s`)

---

## Key Visuals

### OpenFOAM 14 Flow & Mesh Resolution
![Midplane Velocity Contour and Dean Vortices](deliverables/centerline_velocity_contour.png)
![OpenFOAM Cross-Section Mesh Comparison](deliverables/mesh_cross_section.png)

### Simcenter STAR-CCM+ 21.02 Polyhedral Results (`starccm/results/`)
| Centerline Velocity Contour | $\theta = 45^\circ$ Polyhedral + 16 Prism Mesh |
| :---: | :---: |
| ![STAR-CCM+ Velocity Contour](starccm/results/starccm_centerline_velocity.png) | ![STAR-CCM+ Polyhedral Mesh](starccm/results/starccm_mesh_theta45.png) |
| **$\theta = 90^\circ$ Dean Vortex Pair** | **$1D$ Downstream Dean Vortex Pair** |
| ![STAR-CCM+ Dean Theta90](starccm/results/starccm_dean_theta90.png) | ![STAR-CCM+ Dean Out1D](starccm/results/starccm_dean_out1D.png) |

![V&V Residuals, Velocity Profile, and Parallel Scaling](deliverables/vv_residuals_and_scaling.png)

---

## Key Engineering Takeaway

- **Accuracy & Physics Match:** When driven by the same CAD and precursor inlet profile, **OpenFOAM 14 (`snappyHexMesh` + 16L, 1.57M)** and **Simcenter STAR-CCM+ 21.02 (Polyhedral + 16L, 1.47M)** produce virtually identical $\theta = 90^\circ$ velocity/pressure profiles, matching $y^+_{\max} = 0.76$ and agreeing within **1.3%** on $1D$ Dean vortex secondary velocity and **3.1%** on total $\Delta P_t$.
- **Automated Unstructured Workflow Speed:** On ~1.5M-cell automated CAD meshes, STAR-CCM+'s coupled/segregated polyhedral solver converged all 6 residuals below `< 1e-5` in **14.8 min (856 iters)** vs **44.6 min** for `snappyHexMesh` (`12` cores) — while OpenFOAM's `blockMesh` O-grid remains the fastest overall (**7.3 min**, `-0.40%` $\Delta P$ error).
- **Zero-License Scaling & Automation:** OpenFOAM 14 scales freely (`9.20×` on 8 cores with zero per-core or seat licenses) and pairs with headless FreeCAD + Python/AI orchestration (`~50 s` CAD-to-mesh hands-off), making large parametric sweeps and HPC scaling economically unconstrained.

---

## Repository Structure

```text
90-deg-Pipe/
├── cad/
│   └── pipeBend.step                 # Parametric 3D CAD solid (D = 50 mm, Rc = 75 mm)
├── cases/
│   ├── 00_precursor_pipe/            # 2D axisymmetric wedge (60D) for developed inlet BC
│   ├── 01_blockMesh_Ogrid/           # Structured 5-block O-grid (Medium, 420k hex)
│   ├── 01b_blockMesh_Ogrid_Fine/     # Structured 5-block O-grid (Fine GCI ref, 1.14M hex)
│   └── 02_snappyHexMesh_layers/      # FreeCAD STL -> snappyHexMesh + 16 wall layers (1.57M)
├── scripts/
│   ├── build_cad_freecad.py          # Headless FreeCAD STEP + watertight multi-region STL
│   ├── generate_ogrid_blockmesh.py   # Parametric 5-block O-grid blockMeshDict generator
│   ├── map_inlet_profile.py          # Maps precursor (U, k, omega) profile onto 3D inlet patch
│   ├── setup_of_common.py            # Shared OpenFOAM 14 physics, schemes & solver dicts
│   ├── run_scaling_benchmark.py      # 1 -> 16 rank parallel scaling benchmark
│   ├── vv_analysis.py                # Pressure drop, GCI, Ito/Idelchik & Dean vortex metrics
│   ├── generate_visuals.py           # 300-DPI OpenFOAM + STAR-CCM+ V&V plots
│   └── generate_of_vs_star_plot.py   # 2x2 OpenFOAM vs STAR-CCM+ comparison dashboard
├── starccm/
│   ├── README.md                     # Simcenter STAR-CCM+ 21.02 benchmark & runner guide
│   ├── Step01_Geometry.java          # STL/STEP import, bendBox & Fluid boundary setup
│   ├── Step02_Mesh_Polyhedral.java   # Polyhedral + 16 prism layers (y+ < 1)
│   ├── Step02b_Mesh_TrimmedHex.java  # Trimmed Hex + 16 prism layers (y+ < 1)
│   ├── Step03_PhysicsAndBCs.java     # Water k-omega SST + precursor inlet profile
│   ├── Step04_MonitorsAndSolve.java  # V&V planes, < 1e-5 stopping & CSV summary
│   ├── Step05_PostProcess.java       # Scene PNG exports & theta=90 line probe
│   ├── inlet_profile_starccm.csv     # Precursor radial profile for FileTable import
│   ├── run_starccm.sh / .ps1         # Batch runners (Linux & Windows PowerShell)
│   └── results/                      # Exported STAR-CCM+ 21.02 CSVs & 1920x1080 PNGs
└── deliverables/
    ├── openfoam_vs_starccm_comparison.png
    ├── centerline_velocity_contour.png
    ├── mesh_cross_section.png
    ├── vv_residuals_and_scaling.png
    ├── comparison_table.md
    ├── post_and_first_comment.md
    ├── vv_summary.json
    └── timings.json
```

---

## Reproduction Steps

### OpenFOAM 14 (Linux, 100% Headless)
```bash
freecad -c scripts/build_cad_freecad.py
source /opt/openfoam14/etc/bashrc
# See scripts/generate_ogrid_blockmesh.py, scripts/map_inlet_profile.py, and cases/
python3 scripts/vv_analysis.py
python3 scripts/generate_visuals.py
python3 scripts/generate_of_vs_star_plot.py
```

### Simcenter STAR-CCM+ 21.02 (Windows PowerShell / Linux)
```powershell
.\starccm\run_starccm.ps1 -Mesh poly -Np 12
```
See [`starccm/README.md`](starccm/README.md) for GUI macro playback and Trimmed Hex (`-Mesh hex`) instructions.

---

## License

MIT License — see [LICENSE](LICENSE).
