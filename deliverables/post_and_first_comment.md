# Post & 1st Comment Deliverables

---

## Main Post

**3D 90° Pipe Bend V&V in OpenFOAM 14 — Fully Automated, Zero License Cost ($Re = 50{,}000$, $y^+ < 1$)**

Instead of guessing whether an automated CAD-to-mesh pipeline matches a hand-crafted structured hexahedral grid, I benchmarked **both** end-to-end inside **OpenFOAM 14** (`foamRun` / `incompressibleFluid`, steady $k\text{-}\omega\text{ SST}$) on a 3D 90° pipe bend ($D = 0.05\text{ m}$, $R/D = 1.5$, $5D$ inlet, $10D$ outlet, Water at $U_b = 1.004\text{ m/s}$, $De = 28{,}868$):

1. **Structured `blockMesh` 5-block O-Grid** (Medium `420k` & Fine `1.14M` hex cells, GCI reference)
2. **Headless FreeCAD CAD → `snappyHexMesh` + 16 wall layers** (`1.57M` cells, `100%` layer coverage, $\Delta y_1 = 18\ \mu\text{m}$)

Both pipelines used a **precursor fully-developed pipe profile** ($f_D = 0.02048$, $-2.28\%$ vs Petukhov) mapped onto the $5D$ inlet.

**Key V&V Highlights:**
- **Wall Resolution:** $y^+_{\max} = 0.63\text{–}0.76 < 1.0$ across all meshes
- **Mass Conservation:** $< 0.00001\%$ inlet-to-outlet flux imbalance
- **Total $\Delta P$ vs Idelchik Diagram 6-1 ($269.26\text{ Pa}$):** `-0.40%` (O-grid Med), `-1.30%` (`snappyHexMesh`), `-0.94%` static / `+2.38%` total (O-grid Fine, $\text{GCI} = 2.67\%$)
- **Dean Vortex Secondary Peak:** Matches within **`0.46%`** at $\theta = 45^\circ$ and **`0.04%`** at $1D$ downstream!

Attached:
- Midplane velocity magnitude contour & $\theta = 90^\circ$ / $1D$ counter-rotating Dean vortex pairs (`centerline_velocity_contour.png`)
- Cross-section mesh & 10× wall boundary-layer zoom comparing O-grid vs `snappyHexMesh` + 16 layers (`mesh_cross_section.png`)

Full 4-row benchmark table, parallel scaling numbers, and takeaway in the 1st comment 👇

---

## 1st Comment

**4-Row Benchmark Comparison (12 Physical Cores, AMD Ryzen 9 7900X):**

| Metric | `blockMesh` O-Grid (Med) | FreeCAD + `snappyHexMesh` + 16 Layers | `blockMesh` O-Grid (Fine, GCI Ref) |
| :--- | :---: | :---: | :---: |
| **CAD / Mesh Setup Time** | 2.12 s | 49.52 s (1.18 s CAD + 48.34 s mesh) | 6.37 s |
| **Cell Count** | 420,224 (100% hex) | 1,573,108 (100% BL coverage) | 1,144,800 (100% hex) |
| **$\Delta P$ Error (%)** | **-0.40%** ($\Delta P_t$ vs Idelchik) | **-1.30%** ($\Delta P_t$ vs Idelchik) | **-0.94%** ($\Delta P_s$ vs Idelchik) |
| **Wall-Clock Runtime** | 440.2 s (7.3 min) | 2,674.2 s (44.6 min) | 3,887.7 s (64.8 min) |

**Real-World Takeaway: Zero-License Scaling & Python/AI Automation**
- **Zero-License Parallel Scaling:** Measured on the 420k O-grid (200 iterations), scaling went **`1.00×` (1 core, 988 s) → `5.16×` (4 cores, 191 s) → `9.20×` (8 cores, 107 s, `115%` superlinear L3 cache speedup)** before hitting dual-channel DDR5 memory-bandwidth saturation at 12 cores (`6.06×`). With zero per-core HPC license tokens, you can benchmark hardware sweet spots freely and scale parametric sweeps across clusters without paying a single license fee.
- **Python + AI/MCP Automation:** From headless FreeCAD STEP/STL generation (`1.18 s`), precursor profile mapping, `snappyHexMesh` bend-refinement tuning, automated residual/$y^+$/mass-balance gating, VTK Dean-vortex vorticity tracking, to 300-DPI figure rendering—every step is scripted and reproducible in Python (`~50 s` CAD-to-mesh hands-off). Structured O-grid (`420k` cells) still wins **6× on runtime** (`7.3 min` vs `44.6 min`) for clean geometries, while `snappyHexMesh` + layers gives **CAD-to-CFD automation within `< 1.5%` accuracy** when geometry gets too complex for manual blocking.
