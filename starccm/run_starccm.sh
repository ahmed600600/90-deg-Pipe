#!/usr/bin/env bash
# End-to-end headless Simcenter STAR-CCM+ batch runner for 90-deg pipe bend V&V
# Usage: ./run_starccm.sh [poly|hex] [np]
set -euo pipefail

MESH_TYPE="${1:-poly}"
NPROCS="${2:-12}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [[ "$MESH_TYPE" == "poly" ]]; then
    MESH_MACRO="Step02_Mesh_Polyhedral.java"
elif [[ "$MESH_TYPE" == "hex" ]]; then
    MESH_MACRO="Step02b_Mesh_TrimmedHex.java"
else
    echo "Usage: $0 [poly|hex] [np]"
    exit 1
fi

if [[ ! -f "../cad/pipeBend.stl" ]]; then
    echo "Generating CAD STL via FreeCAD..."
    freecad -c ../scripts/build_cad_freecad.py
fi

echo "Running STAR-CCM+ pipeline ($MESH_TYPE, np=$NPROCS)..."
starccm+ -np "$NPROCS" -new \
    -batch "Step01_Geometry.java,${MESH_MACRO},Step03_PhysicsAndBCs.java,Step04_MonitorsAndSolve.java,Step05_PostProcess.java" \
    | tee "starccm_${MESH_TYPE}_run.log"
