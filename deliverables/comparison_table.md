# 4-Row Pipeline Comparison Table (OpenFOAM 14, Re = 50,000 Water)

**Geometry:** 3D 90° Pipe Bend ($D = 0.05\text{ m}$, $R/D = 1.5$, $5D$ inlet, $10D$ outlet)  
**Physics:** Water at 20 °C ($\rho = 998.2\text{ kg/m}^3$, $\nu = 1.004 \times 10^{-6}\text{ m}^2/\text{s}$, $U_b = 1.004\text{ m/s}$, $De = 28{,}868$), steady RANS $k\text{-}\omega\text{ SST}$, wall-resolved $y^+_{\max} < 1$ ($\Delta y_1 = 15\text{–}18\ \mu\text{m}$), fully-developed precursor inlet profile.  
**Hardware:** AMD Ryzen 9 7900X (12 physical cores), 12 MPI ranks (`scotch` decomposition).  
**Empirical Reference:** Idelchik Diagram 6-1 smooth 90° bend + 15D straight pipe ($\Delta P_{\text{Idelchik}} = 269.26\text{ Pa}$, $K_{\text{sys}} = 0.5352$; Petukhov smooth pipe $f_D = 0.02096$; Ito 1960 $\Delta P_{\text{Ito}} = 286.76\text{ Pa}$).

| Metric | `blockMesh` O-Grid (Medium) | FreeCAD CAD + `snappyHexMesh` + 16 Layers | `blockMesh` O-Grid (Fine, GCI Ref) |
| :--- | :---: | :---: | :---: |
| **1. CAD / Mesh Setup Time** | **2.12 s** (`blockMesh` script) | **49.52 s** (1.18 s CAD + 48.34 s mesh) | **6.37 s** (`blockMesh` script) |
| **2. Cell Count** | **420,224** (100% hex) | **1,573,108** (100% wall BL coverage) | **1,144,800** (100% hex) |
| **3. $\Delta P$ Error (%)** | **-0.40%** ($\Delta P_t = 268.20\text{ Pa}$ vs Idelchik)<br>*(static $\Delta P_s = 261.32\text{ Pa}$, -2.03% vs Fine)* | **-1.30%** ($\Delta P_t = 265.75\text{ Pa}$ vs Idelchik)<br>*(static $\Delta P_s = 258.43\text{ Pa}$, -1.10% vs Med)* | **-0.94%** ($\Delta P_s = 266.72\text{ Pa}$ vs Idelchik)<br>*(total $\Delta P_t = 275.66\text{ Pa}$, +2.38%; GCI = 2.67%)* |
| **4. Wall-Clock Runtime (12 cores)** | **440.2 s (7.3 min)** | **2,674.2 s (44.6 min)** | **3,887.7 s (64.8 min)** |

### Additional V&V Gates Summary
- **Wall $y^+$ (`min / avg / max`):** Med `0.10 / 0.47 / 0.76` | snappy `0.05 / 0.51 / 0.76` | Fine `0.07 / 0.39 / 0.63` — **all $< 1.0$**
- **Mass Flow Balance Error:** Med `0.000006%` | snappy `0.000001%` | Fine `0.000000%` — **all $\ll 0.1\%$**
- **Dean Vortex Secondary Flow (`U_sec,max / U_b`):**
  - $\theta = 45^\circ$: Med `0.5326` | snappy `0.5368` (`+0.46%` vs Fine) | Fine `0.5343`
  - $1D$ downstream: snappy `0.5166` (`-0.04%` vs Fine) | Fine `0.5168`
- **Zero-License Parallel Scaling (420k O-Grid, 200 iterations):**
  - `1 core`: `988.3 s` (`1.00×`)
  - `4 cores`: `191.5 s` (`5.16×`, `129.0%` superlinear L3 cache efficiency)
  - `8 cores`: `107.5 s` (**`9.20×`**, `115.0%` efficiency — optimal bandwidth/cache sweet spot)
  - `12 cores`: `163.0 s` (`6.06×`, `50.5%` efficiency — dual-channel DDR5 memory-bandwidth saturation)
