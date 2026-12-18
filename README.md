# 3D 90° Pipe Bend CFD & V&V in OpenFOAM 14

Automated, 100% headless **CAD → Mesh → Solve → V&V → Visualization** benchmark comparing a structured 5-block hexahedral `blockMesh` O-grid against an automated **FreeCAD → `snappyHexMesh` + boundary layers** pipeline in **OpenFOAM 14** (`foamRun` / `incompressibleFluid`, steady $k\text{-}\omega\text{ SST}$, wall-resolved $y^+_{\max} < 1$).

![Midplane Velocity Contour and Dean Vortices](deliverables/centerline_velocity_contour.png)

---

## Technical Setup

- **Geometry:** 3D 90° circular pipe bend ($D = 0.05\text{ m}$, $R/D = 1.5$, $R_c = 0.075\text{ m}$, $5D$ straight inlet, $10D$ straight outlet)
- **Fluid & Flow Regime:** Water at 20 °C ($\rho = 998.2\text{ kg/m}^3$, $\nu = 1.004 \times 10^{-6}\text{ m}^2/\text{s}$, $U_b = 1.004\text{ m/s}$, $Re = 50{,}000$, $De = 28{,}868$)
- **Inlet Boundary Condition:** Fully-developed $(U(r), k(r), \omega(r))$ profile mapped from a 2D axisymmetric $60D$ precursor pipe (`cases/00_precursor_pipe`, $f_D = 0.02048$, $-2.28\%$ vs Petukhov)
- **Turbulence & Wall Resolution:** Steady RANS $k\text{-}\omega\text{ SST}$, $\Delta y_1 = 15\text{–}18\ \mu\text{m}$ targeting $y^+_{\max} < 1$ on all walls
- **Empirical Reference:** Idelchik Diagram 6-1 smooth 90° bend + $15D$ straight pipe ($\Delta P_{\text{Idelchik}} = 269.26\text{ Pa}$, $K_{\text{sys}} = 0.5352$; Ito 1960 $\Delta P_{\text{Ito}} = 286.76\text{ Pa}$)

---

## 4-Row Pipeline Comparison (12 Physical Cores, AMD Ryzen 9 7900X)

| Metric | `blockMesh` O-Grid (Medium) | FreeCAD CAD + `snappyHexMesh` + 16 Layers | `blockMesh` O-Grid (Fine, GCI Ref) |
| :--- | :---: | :---: | :---: |
| **1. CAD / Mesh Setup Time** | **2.12 s** (`blockMesh` script) | **49.52 s** (1.18 s CAD + 48.34 s mesh) | **6.37 s** (`blockMesh` script) |
| **2. Cell Count** | **420,224** (100% hex) | **1,573,108** (100% wall BL coverage) | **1,144,800** (100% hex) |
| **3. $\Delta P$ Error (%)** | **-0.40%** ($\Delta P_t = 268.20\text{ Pa}$ vs Idelchik)<br>*(static $\Delta P_s = 261.32\text{ Pa}$, -2.03% vs Fine)* | **-1.30%** ($\Delta P_t = 265.75\text{ Pa}$ vs Idelchik)<br>*(static $\Delta P_s = 258.43\text{ Pa}$, -1.10% vs Med)* | **-0.94%** ($\Delta P_s = 266.72\text{ Pa}$ vs Idelchik)<br>*(total $\Delta P_t = 275.66\text{ Pa}$, +2.38%; GCI = 2.67%)* |
| **4. Wall-Clock Runtime (12 cores)** | **440.2 s (7.3 min)** | **2,674.2 s (44.6 min)** | **3,887.7 s (64.8 min)** |

### Key Verification & Validation Gates
- **Wall $y^+$ (`min / avg / max`):** `0.10 / 0.47 / 0.76` (Med O-grid) · `0.05 / 0.51 / 0.76` (`snappyHexMesh`) · `0.07 / 0.39 / 0.63` (Fine O-grid) — all strictly `< 1.0`
- **Mass Flow Imbalance:** `0.000006%` (Med) · `0.000001%` (`snappyHexMesh`) · `0.000000%` (Fine) — all `<< 0.1%`
- **Dean Vortex Secondary Peak ($U_{\text{sec,max}}/U_b$):**
  - $\theta = 45^\circ$: `0.5326` (Med) · `0.5368` (`snappyHexMesh`, `+0.46%` vs Fine) · `0.5343` (Fine)
  - $1D$ downstream: `0.5166` (`snappyHexMesh`) vs `0.5168` (Fine, `-0.04%`)
- **Zero-License Parallel Scaling (`420,224` hex cells, 200 SIMPLE iterations):**
  - `1 core`: `988.3 s` (`1.00×`) → `4 cores`: `191.5 s` (`5.16×`, `129.0%` L3 cache efficiency) → `8 cores`: `107.5 s` (**`9.20×`**, `115.0%` efficiency) → `12 cores`: `163.0 s` (`6.06×`, `50.5%` memory-bandwidth limit)

![Cross-Section Mesh Comparison](deliverables/mesh_cross_section.png)

![V&V Residuals, Velocity Profile, and Parallel Scaling](deliverables/vv_residuals_and_scaling.png)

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
│   └── generate_visuals.py           # 300-DPI contour, Dean streamline, mesh & V&V plots
├── starccm/
│   ├── README.md                     # Simcenter STAR-CCM+ 21.02 benchmark & runner guide
│   ├── Step01_Geometry.java          # STL/STEP import, bendBox & Fluid boundary setup
│   ├── Step02_Mesh_Polyhedral.java   # Polyhedral + 16 prism layers (y+ < 1)
│   ├── Step02b_Mesh_TrimmedHex.java  # Trimmed Hex + 16 prism layers (y+ < 1)
│   ├── Step03_PhysicsAndBCs.java     # Water k-omega SST + precursor inlet profile
│   ├── Step04_MonitorsAndSolve.java  # V&V planes, < 1e-5 stopping & CSV summary
│   ├── Step05_PostProcess.java       # Scene PNG exports & theta=90 line probe
│   ├── inlet_profile_starccm.csv     # Precursor radial profile for FileTable import
│   ├── run_starccm.sh                # Linux batch runner
│   └── run_starccm.ps1               # Windows PowerShell batch runner
└── deliverables/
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

Requires **OpenFOAM 14**, **Python 3** (`numpy`, `scipy`, `matplotlib`, `vtk`), and **FreeCAD** (headless CLI for STL regeneration).

```bash
# 1. Generate parametric CAD (STEP + watertight multi-region STL in meters)
freecad -c scripts/build_cad_freecad.py

# 2. Run precursor pipe (if regenerating developed_inlet_profile.csv)
source /opt/openfoam14/etc/bashrc
blockMesh -case cases/00_precursor_pipe
foamRun -case cases/00_precursor_pipe

# 3a. Structured O-grid pipeline (Medium / Fine)
mkdir -p cases/01_blockMesh_Ogrid/constant/geometry
cp cad/walls.stl cases/01_blockMesh_Ogrid/constant/geometry/walls.stl
blockMesh -case cases/01_blockMesh_Ogrid
python3 scripts/map_inlet_profile.py --case cases/01_blockMesh_Ogrid
decomposePar -case cases/01_blockMesh_Ogrid
mpirun -np 8 foamRun -parallel -case cases/01_blockMesh_Ogrid
reconstructPar -latestTime -case cases/01_blockMesh_Ogrid

# 3b. CAD -> snappyHexMesh + 16 boundary layers pipeline
mkdir -p cases/02_snappyHexMesh_layers/constant/geometry
cp cad/pipeBend.stl cases/02_snappyHexMesh_layers/constant/geometry/pipeBend.stl
blockMesh -case cases/02_snappyHexMesh_layers
surfaceFeatures -case cases/02_snappyHexMesh_layers
decomposePar -force -case cases/02_snappyHexMesh_layers
mpirun -np 12 snappyHexMesh -parallel -overwrite -case cases/02_snappyHexMesh_layers
reconstructPar -constant -case cases/02_snappyHexMesh_layers
python3 scripts/map_inlet_profile.py --case cases/02_snappyHexMesh_layers
potentialFoam -case cases/02_snappyHexMesh_layers
decomposePar -force -case cases/02_snappyHexMesh_layers
mpirun -np 12 foamRun -parallel -case cases/02_snappyHexMesh_layers
reconstructPar -latestTime -case cases/02_snappyHexMesh_layers

# 4. Sample surfaces & regenerate V&V metrics and figures
for c in 01_blockMesh_Ogrid 01b_blockMesh_Ogrid_Fine 02_snappyHexMesh_layers; do
    postProcess -func surfaces -latestTime -case cases/$c
done
python3 scripts/vv_analysis.py
python3 scripts/generate_visuals.py
```

---

## License

MIT License — see [LICENSE](LICENSE).
