# Simcenter STAR-CCM+ Java Macros — 3D 90° Pipe Bend V&V Benchmark

Modular, standalone `StarMacro` suite matching the exact **OpenFOAM 14** 3D 90° pipe bend case ($D = 0.05\text{ m}$, $R/D = 1.5$, $5D$ inlet, $10D$ outlet, Water at 20 °C, $Re = 50{,}000$, $U_b = 1.004\text{ m/s}$, steady $k\text{-}\omega\text{ SST}$, wall-resolved $y^+_{\max} < 1$) for direct **OpenFOAM vs STAR-CCM+** benchmarking.

## Macro Files

| File | Purpose | Output |
| :--- | :--- | :--- |
| `inlet_profile_starccm.csv` | Precursor fully-developed radial profile ($r, U_x, k, \omega$) | Imported as `FileTable` |
| `Step01_Geometry.java` | Imports `../cad/pipeBend.stl` (in m), builds `bendBox`, assigns `Fluid` region & boundaries | `pipeBend_01_geom.sim` |
| `Step02_Mesh_Polyhedral.java` | Polyhedral + 16 prism layers ($\Delta y_1 = 18\ \mu\text{m}$, $1.57\text{ mm}$ BL, `bendBox` $1.0\text{ mm}$) | `pipeBend_02_poly_mesh.sim` |
| `Step02b_Mesh_TrimmedHex.java` | Trimmed Hex + 16 prism layers ($\Delta y_1 = 18\ \mu\text{m}$, $1.57\text{ mm}$ BL, `bendBox` $0.95\text{ mm}$) | `pipeBend_02_hex_mesh.sim` |
| `Step03_PhysicsAndBCs.java` | Water 20 °C ($\rho = 998.2$, $\mu = 1.0021928\times 10^{-3}$), $k\text{-}\omega\text{ SST}$ All-$y^+$, 2nd-order, mapped inlet | `pipeBend_03_setup.sim` |
| `Step04_MonitorsAndSolve.java` | Derived planes (`midplane_z0`, `theta45`, `theta90`, `out1D`, `out2D`), V&V reports, `< 1e-5` residual stop, timed solve | `pipeBend_04_solved.sim`, `starccm_results_summary.csv`, `starccm_timings.csv` |
| `Step05_PostProcess.java` | Exports 1920×1080 PNGs (`centerline`, `mesh`, `Dean`, `residuals`) & `theta90_centerline_starccm.csv` | `starccm_*.png`, CSV probe |

## How to Run

### Option A — Automated Batch CLI (Linux / Windows)
Ensure `cad/pipeBend.stl` exists (if cloned fresh from GitHub, regenerate it in ~1.2 s with `freecad -c scripts/build_cad_freecad.py`, or switch `Step01_Geometry.java` to `importCadPart` on `cad/pipeBend.step`).

```bash
# Linux (Polyhedral or Trimmed Hex on 12 cores)
chmod +x starccm/run_starccm.sh
./starccm/run_starccm.sh poly 12
./starccm/run_starccm.sh hex 12
```

```powershell
# Windows PowerShell (from C:\Users\Admin\Desktop\90-pipe-star)
cd C:\Users\Admin\Desktop\90-pipe-star
.\run_starccm.ps1 -Mesh poly -Np 12
.\run_starccm.ps1 -Mesh hex -Np 12
```

### Option B — Step-by-Step in STAR-CCM+ GUI
1. Launch STAR-CCM+ and open a new simulation (`-new`). The macros default to `C:\Users\Admin\Desktop\90-pipe-star` (falling back to the `.sim` session directory).
2. **Macros → Play Macro** in sequence:
   1. `Step01_Geometry.java`
   2. `Step02_Mesh_Polyhedral.java` *(or `Step02b_Mesh_TrimmedHex.java`)*
   3. `Step03_PhysicsAndBCs.java`
   4. `Step04_MonitorsAndSolve.java`
   5. `Step05_PostProcess.java`

## Mapping Results into the 4-Row Comparison Table

`Step04_MonitorsAndSolve.java` and `starccm_timings.csv` output the exact rows needed to add a STAR-CCM+ column alongside OpenFOAM 14:

1. **CAD / Mesh Setup Time:** `step01_geometry_sec + step02_*_mesh_sec` from `starccm_timings.csv`
2. **Cell Count:** `cell_count` from `starccm_results_summary.csv`
3. **$\Delta P$ Error (%):** `dP_err_Idelchik_pct` (`(dP_total - 269.26) / 269.26 * 100`)
4. **Wall-Clock Runtime:** `solve_wall_sec` from `starccm_results_summary.csv`

> **Version Note:** Written for Simcenter STAR-CCM+ 2020–24xx Java API (`star.common`, `star.meshing`, `star.dualmesher`, `star.trimmer`, `star.prismmesher`, `star.kwturb`). If your STAR-CCM+ release uses a slightly different `importStlParts` overload or `PartsTargetSurfaceSize` method signature, record a 1-step dummy macro on STL import in your GUI and swap that single call in `Step01_Geometry.java`.
