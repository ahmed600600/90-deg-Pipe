#!/usr/bin/env python3
"""Write shared OpenFOAM 14 physics, schemes, solver, and decomposePar dictionaries for a 3D pipe bend case."""
import argparse
import os


PHYSICAL_PROPERTIES = """FoamFile
{
    format      ascii;
    class       dictionary;
    location    "constant";
    object      physicalProperties;
}

viscosityModel  constant;
nu              1.004e-6;
"""

MOMENTUM_TRANSPORT = """FoamFile
{
    format      ascii;
    class       dictionary;
    location    "constant";
    object      momentumTransport;
}

simulationType  RAS;

RAS
{
    model           kOmegaSST;
    turbulence      on;
}
"""

FV_SCHEMES = """FoamFile
{
    format      ascii;
    class       dictionary;
    location    "system";
    object      fvSchemes;
}

ddtSchemes
{
    default         steadyState;
}

gradSchemes
{
    default         cellLimited Gauss linear 1;
}

divSchemes
{
    default         none;
    div(phi,U)      bounded Gauss linearUpwindV grad(U);
    div(phi,k)      bounded Gauss linearUpwind grad(k);
    div(phi,omega)  bounded Gauss linearUpwind grad(omega);
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}

laplacianSchemes
{
    default         Gauss linear corrected;
}

interpolationSchemes
{
    default         linear;
}

snGradSchemes
{
    default         corrected;
}

wallDist
{
    method meshWave;
}
"""

FV_SOLUTION = """FoamFile
{
    format      ascii;
    class       dictionary;
    location    "system";
    object      fvSolution;
}

solvers
{
    p
    {
        solver          GAMG;
        smoother        DICGaussSeidel;
        tolerance       1e-7;
        relTol          0.01;
        maxIter         100;
    }

    Phi
    {
        $p;
    }

    "(U|k|omega)"
    {
        solver          smoothSolver;
        smoother        symGaussSeidel;
        tolerance       1e-8;
        relTol          0.1;
    }
}

SIMPLE
{
    nNonOrthogonalCorrectors 1;
    residualControl
    {
        p               5e-6;
        U               5e-6;
        "(k|omega)"     5e-6;
    }
}

potentialFlow
{
    nNonOrthogonalCorrectors 10;
}

relaxationFactors
{
    fields
    {
        p               0.3;
    }
    equations
    {
        U               0.7;
        k               0.5;
        omega           0.5;
    }
}
"""


def control_dict(end_time=1500, write_interval=500, write_format="ascii"):
    return f"""FoamFile
{{
    format      ascii;
    class       dictionary;
    location    "system";
    object      controlDict;
}}

solver          incompressibleFluid;

startFrom       latestTime;
startTime       0;
stopAt          endTime;
endTime         {end_time};
deltaT          1;

writeControl    timeStep;
writeInterval   {write_interval};
purgeWrite      1;

writeFormat     {write_format};
writePrecision  8;
writeCompression off;
timeFormat      general;
timePrecision   6;
runTimeModifiable true;

functions
{{
    #includeFunc residuals(p, U, k, omega)

    yPlus1
    {{
        type            yPlus;
        libs            ("libfieldFunctionObjects.so");
        patches         (walls);
        writeControl    timeStep;
        writeInterval   50;
        writeFields     false;
    }}

    inletFlow
    {{
        type            surfaceFieldValue;
        libs            ("libfieldFunctionObjects.so");
        writeControl    timeStep;
        writeInterval   25;
        writeFields     false;
        patch           inlet;
        fields          (phi);
        operation       sum;
    }}

    outletFlow
    {{
        type            surfaceFieldValue;
        libs            ("libfieldFunctionObjects.so");
        writeControl    timeStep;
        writeInterval   25;
        writeFields     false;
        patch           outlet;
        fields          (phi);
        operation       sum;
    }}

    inletP
    {{
        type            surfaceFieldValue;
        libs            ("libfieldFunctionObjects.so");
        writeControl    timeStep;
        writeInterval   25;
        writeFields     false;
        patch           inlet;
        fields          (p);
        operation       areaAverage;
    }}

    outletP
    {{
        type            surfaceFieldValue;
        libs            ("libfieldFunctionObjects.so");
        writeControl    timeStep;
        writeInterval   25;
        writeFields     false;
        patch           outlet;
        fields          (p);
        operation       areaAverage;
    }}
}}
"""


def decompose_dict(n_procs=16):
    return f"""FoamFile
{{
    format      ascii;
    class       dictionary;
    location    "system";
    object      decomposeParDict;
}}

numberOfSubdomains {n_procs};

method          scotch;
"""


def write_case_common(case_dir, n_procs=12, end_time=1500, write_interval=500, write_format="ascii"):
    os.makedirs(os.path.join(case_dir, "constant"), exist_ok=True)
    os.makedirs(os.path.join(case_dir, "system"), exist_ok=True)
    os.makedirs(os.path.join(case_dir, "0"), exist_ok=True)

    files = {
        os.path.join(case_dir, "constant", "physicalProperties"): PHYSICAL_PROPERTIES,
        os.path.join(case_dir, "constant", "momentumTransport"): MOMENTUM_TRANSPORT,
        os.path.join(case_dir, "system", "fvSchemes"): FV_SCHEMES,
        os.path.join(case_dir, "system", "fvSolution"): FV_SOLUTION,
        os.path.join(case_dir, "system", "controlDict"): control_dict(end_time, write_interval, write_format),
        os.path.join(case_dir, "system", "decomposeParDict"): decompose_dict(n_procs),
    }
    for path, content in files.items():
        with open(path, "w") as fh:
            fh.write(content)
    print(f"Wrote common OF14 dictionaries to {case_dir}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--nprocs", type=int, default=12)
    ap.add_argument("--end-time", type=int, default=1500)
    ap.add_argument("--write-interval", type=int, default=500)
    ap.add_argument("--write-format", default="ascii")
    args = ap.parse_args()
    write_case_common(args.case, args.nprocs, args.end_time, args.write_interval, args.write_format)
