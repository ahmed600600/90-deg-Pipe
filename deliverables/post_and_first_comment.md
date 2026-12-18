# Post & 1st Comment Deliverables (OpenFOAM 14 vs Simcenter STAR-CCM+ 21.02)

---

## Main Post

**OpenFOAM 14 vs Simcenter STAR-CCM+ 21.02 — Same Geometry, Same Physics, Live Benchmark ($Re = 50{,}000$, $y^+ < 1$)**

Instead of debating commercial vs open-source CFD in the abstract, I ran **both** head-to-head on the exact same 3D 90° pipe bend ($D = 0.05\text{ m}$, $R/D = 1.5$, $5D$ inlet, $10D$ outlet, Water at $U_b = 1.004\text{ m/s}$, steady $k\text{-}\omega\text{ SST}$, $\Delta y_1 = 18\ \mu\text{m}$):

1. **OpenFOAM 14 `blockMesh` 5-block O-Grid** (`420k` Medium & `1.14M` Fine GCI reference)
2. **OpenFOAM 14 `snappyHexMesh` + 16 wall layers** (`1.57M` cells, `100%` wall coverage)
3. **Simcenter STAR-CCM+ 21.02 Polyhedral + 16 prism layers** (`1.47M` cells, automated via Java macro)

Both solvers used the **exact same watertight FreeCAD STL** and the **exact same 61-point fully-developed precursor inlet profile** ($f_D = 0.02048$).

**Key V&V Highlights:**
- **Wall $y^+$:** $y^+_{\max} = 0.63\text{–}0.76 < 1.0$ across every single run (`0.7625` in `snappyHexMesh` vs `0.7621` in STAR-CCM+!)
- **Mass Conservation:** `< 0.00002%` imbalance across all 4 runs
- **Dean Vortex & Centerline Match:** OpenFOAM `snappyHexMesh` and STAR-CCM+ Polyhedral overlap almost identically at $\theta = 90^\circ$ and match within **`1.3%`** on $1D$ downstream Dean secondary peak ($0.517$ vs $0.510\,U_b$)
- **System $\Delta P_t$ vs Idelchik ($269.26\text{ Pa}$):** `-0.40%` (OF14 Med), `-1.30%` (OF14 snappy), `+2.38%` total / `-0.94%` static (OF14 Fine), `-4.34%` (STAR-CCM+ Poly)

Attached:
- 2×2 Head-to-head dashboard (`openfoam_vs_starccm_comparison.png`)
- Midplane velocity contour & $\theta = 90^\circ$ / $1D$ Dean vortex pairs (`centerline_velocity_contour.png`)
- Cross-section mesh & 10× wall boundary-layer zoom (`mesh_cross_section.png`)

Full 4-row table, runtime comparison, and zero-license takeaway in the 1st comment 👇

---

## 1st Comment

**4-Row Benchmark Comparison (AMD Ryzen 9 7900X):**

| Metric | OF14 `blockMesh` (Med) | OF14 `snappyHexMesh` + 16L | OF14 `blockMesh` (Fine Ref) | STAR-CCM+ 21.02 Poly + 16L |
| :--- | :---: | :---: | :---: | :---: |
| **CAD / Mesh Setup Time** | 2.12 s | 49.52 s | 6.37 s | 106.87 s |
| **Cell Count** | 420,224 (hex) | 1,573,108 (100% BL) | 1,144,800 (hex) | 1,472,673 (poly + prism) |
| **$\Delta P$ Error (%)** | **-0.40%** ($\Delta P_t$) | **-1.30%** ($\Delta P_t$) | **-0.94%** ($\Delta P_s$) | **-4.34%** ($\Delta P_t$) |
| **Wall-Clock Runtime** | **7.3 min** (12 cores) | **44.6 min** (12 cores) | **64.8 min** (12 cores) | **14.8 min** (856 iters, `< 1e-5`) |

**Real-World Takeaway: Where Each Tool Wins**
1. **STAR-CCM+ Polyhedral shines on rapid unstructured convergence:** On ~1.5M automated CAD cells, STAR-CCM+ hit `< 1e-5` across all 6 equations in **14.8 min** (`856` iterations) vs **44.6 min** for `snappyHexMesh`.
2. **OpenFOAM `blockMesh` O-grid wins overall speed & accuracy when geometry is blockable:** **7.3 min** total solve and `-0.40%` vs Idelchik.
3. **Zero-License Scaling & Python/AI Automation:** OpenFOAM 14 scaled **`1.00×` (1 core) → `5.16×` (4 cores) → `9.20×` (8 cores, `115%` L3 cache efficiency)** with zero per-core or token fees — and the entire workflow (FreeCAD CAD → `blockMesh`/`snappyHexMesh`/STAR-CCM+ Java macros → V&V checks → 300-DPI plots) is scripted end-to-end.

Full scripts, OpenFOAM cases, and STAR-CCM+ Java macros: https://github.com/ahmed600600/90-deg-Pipe
