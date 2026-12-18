#!/usr/bin/env python3
"""Run parallel scaling benchmark (1, 4, 8, 12 cores + 16 threads) and 12-core Medium solve timing."""
import json
import os
import shutil
import subprocess
import time

SRC_CASE = "/home/ahmed/90-deg-Pipe/cases/01_blockMesh_Ogrid"
BENCH_CASE = "/tmp/bench_ogrid_med"
TIMINGS_JSON = "/home/ahmed/90-deg-Pipe/deliverables/timings.json"


def reset_bench_case(end_time=200, write_interval=500, residual_ctrl=False):
    if os.path.exists(BENCH_CASE):
        shutil.rmtree(BENCH_CASE)
    os.makedirs(BENCH_CASE, exist_ok=True)
    for sub in ["0", "constant", "system"]:
        shutil.copytree(os.path.join(SRC_CASE, sub), os.path.join(BENCH_CASE, sub))
    # Update controlDict: no intermediate I/O skew during scaling benchmark
    cd_path = os.path.join(BENCH_CASE, "system", "controlDict")
    cd = open(cd_path).read()
    cd = cd.replace("endTime         1500;", f"endTime         {end_time};")
    cd = cd.replace("writeInterval   500;", f"writeInterval   {write_interval};")
    # Remove functionObjects overhead or keep identical? Keep identical except writeInterval
    open(cd_path, "w").write(cd)
    if not residual_ctrl:
        fvs_path = os.path.join(BENCH_CASE, "system", "fvSolution")
        fvs = open(fvs_path).read()
        fvs = fvs.replace("5e-6;", "1e-12;")
        open(fvs_path, "w").write(fvs)


def set_nprocs(n_procs):
    dp_path = os.path.join(BENCH_CASE, "system", "decomposeParDict")
    txt = f"""FoamFile
{{
    format      ascii;
    class       dictionary;
    location    "system";
    object      decomposeParDict;
}}
numberOfSubdomains {n_procs};
method          scotch;
"""
    open(dp_path, "w").write(txt)


def main():
    scaling = []
    # Fixed 200-iteration benchmark across 1, 4, 8, 12 physical cores + 16 threads
    configs = [(1, False), (4, False), (8, False), (12, False), (16, True)]
    t1 = None
    for np_count, hwthread in configs:
        reset_bench_case(end_time=200, write_interval=500, residual_ctrl=False)
        if np_count == 1:
            t0 = time.perf_counter()
            r = subprocess.run(["foamRun", "-case", BENCH_CASE], capture_output=True, text=True)
            dt = time.perf_counter() - t0
        else:
            set_nprocs(np_count)
            rd = subprocess.run(["decomposePar", "-force", "-case", BENCH_CASE], capture_output=True, text=True)
            if rd.returncode != 0:
                raise RuntimeError(rd.stderr)
            cmd = ["mpirun"]
            if hwthread:
                cmd.append("--use-hwthread-cpus")
            cmd += ["-np", str(np_count), "foamRun", "-parallel", "-case", BENCH_CASE]
            t0 = time.perf_counter()
            r = subprocess.run(cmd, capture_output=True, text=True)
            dt = time.perf_counter() - t0
        if r.returncode != 0:
            raise RuntimeError(f"np={np_count} failed:\n" + r.stderr[-600:])
        if t1 is None:
            t1 = dt
        speedup = t1 / dt
        eff = speedup / np_count * 100.0
        scaling.append({
            "cores": np_count,
            "hwthreads": hwthread,
            "wall_sec_200iter": round(dt, 3),
            "speedup": round(speedup, 3),
            "efficiency_pct": round(eff, 2),
        })
        print(f"np={np_count:2d} (hw={str(hwthread):5s}): {dt:7.3f} s | speedup={speedup:5.2f}x | eff={eff:5.1f}%", flush=True)

    # Full 12-core apples-to-apples convergence timing of Medium O-grid
    reset_bench_case(end_time=1500, write_interval=500, residual_ctrl=True)
    set_nprocs(12)
    subprocess.run(["decomposePar", "-force", "-case", BENCH_CASE], check=True, capture_output=True)
    t0 = time.perf_counter()
    r = subprocess.run(["mpirun", "-np", "12", "foamRun", "-parallel", "-case", BENCH_CASE], capture_output=True, text=True)
    dt_full = time.perf_counter() - t0
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-600:])
    print(f"Full Medium O-grid convergence on 12 cores: {dt_full:.3f} s", flush=True)

    if os.path.exists(BENCH_CASE):
        shutil.rmtree(BENCH_CASE)

    d = json.load(open(TIMINGS_JSON))
    d["scaling_200iter"] = scaling
    d["ogrid_med_solve_12c_sec"] = round(dt_full, 3)
    json.dump(d, open(TIMINGS_JSON, "w"), indent=2)
    print("Updated", TIMINGS_JSON)


if __name__ == "__main__":
    main()
