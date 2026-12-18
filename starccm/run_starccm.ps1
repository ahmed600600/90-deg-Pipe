# End-to-end headless Simcenter STAR-CCM+ batch runner (Windows PowerShell)
# Usage: .\run_starccm.ps1 -Mesh poly -Np 12
param(
    [ValidateSet("poly", "hex")]
    [string]$Mesh = "poly",
    [int]$Np = 12
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$MeshMacro = if ($Mesh -eq "poly") { "Step02_Mesh_Polyhedral.java" } else { "Step02b_Mesh_TrimmedHex.java" }

if (-not (Test-Path ".\cad\pipeBend.stl") -and -not (Test-Path ".\pipeBend.stl") -and -not (Test-Path "..\cad\pipeBend.stl")) {
    Write-Error "Missing pipeBend.stl in .\cad\, .\, or ..\cad\."
}

$Macros = "Step01_Geometry.java,$MeshMacro,Step03_PhysicsAndBCs.java,Step04_MonitorsAndSolve.java,Step05_PostProcess.java"
Write-Host "Running Simcenter STAR-CCM+ ($Mesh, -np $Np)..."
& starccm+ -np $Np -new -batch $Macros | Tee-Object -FilePath "starccm_${Mesh}_run.log"
