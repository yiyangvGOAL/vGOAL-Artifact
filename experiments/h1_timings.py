#!/usr/bin/env python3
"""H1 - Runtime active safety overhead (Section 6.2, Table 1).

Drives the offline vGOAL interpreter on the three-agent warehouse story under
three scenarios (error-free / non-fatal / fatal) and records, for every
reasoning cycle:

    scenario, cycle, active_agents, decisions, safety_time_s, safety_calls,
    decision_time_s

into data/h1_timings.csv. It also micro-benchmarks the safety check in
isolation (safety_checking called 100000x on a representative derived state) to
report the per-check cost free of wrapper overhead.

Safety enforcement in vGOAL is a set-inclusion test over the least-fixpoint
derived substate properties (`safety_checking`), applied to the predicted next
state before an action is committed. This script quantifies that its cost is
orders of magnitude below the full reasoning cycle (`DM_generation`).

Run (from the repo root):
    python3 experiments/h1_timings.py
"""
import builtins
import csv
import io
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
INTERP = os.path.join(ROOT, "interpreter")
TRACES = os.path.join(INTERP, "traces")
sys.path.insert(0, INTERP)

import Interpreter as DG            # noqa: E402  (offline interpreter; safe to import)

ROWS = []
CUR = {"safety_time": 0.0, "safety_calls": 0}
SAMPLE = {}
STATE = {"scenario": "error-free", "choice": "1"}      # current run, read by the patches

_orig_sc = DG.safety_checking
_orig_dm = DG.DM_generation

SCENARIOS = [("1", "error-free"), ("2", "non-fatal"), ("3", "fatal")]


def timed_safety_checking(atoms_rep, safety):
    if "args" not in SAMPLE:
        SAMPLE["args"] = (atoms_rep, safety)
    t = time.perf_counter()
    r = _orig_sc(atoms_rep, safety)
    CUR["safety_time"] += time.perf_counter() - t
    CUR["safety_calls"] += 1
    return r


def timed_dm(*a, **k):
    CUR["safety_time"] = 0.0
    CUR["safety_calls"] = 0
    t = time.perf_counter()
    res = _orig_dm(*a, **k)
    dt = time.perf_counter() - t
    agents, next_move = res[0], res[1]
    dummy = a[9]
    scen = STATE["scenario"]
    n_active = sum(1 for ag in agents if ag.name not in dummy and (ag.belief_base or ag.goals))
    n_dec = sum(1 for v in next_move.values() if v)
    ROWS.append({"scenario": scen,
                 "cycle": sum(1 for r in ROWS if r["scenario"] == scen) + 1,
                 "active_agents": n_active,
                 "decisions": n_dec,
                 "safety_time_s": f"{CUR['safety_time']:.3e}",
                 "safety_calls": CUR["safety_calls"],
                 "decision_time_s": f"{dt:.4f}"})
    return res


def microbenchmark_safety(n=100000):
    if "args" not in SAMPLE:
        return None
    atoms_rep, safety = SAMPLE["args"]
    t = time.perf_counter()
    for _ in range(n):
        _orig_sc(atoms_rep, safety)
    return (time.perf_counter() - t) / n


def main():
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)

    # install instrumentation + input/stdout patches, then drive the story
    DG.safety_checking = timed_safety_checking
    DG.DM_generation = timed_dm
    builtins.input = lambda *a, **k: STATE["choice"]
    real_stdout = sys.stdout
    cwd = os.getcwd()
    os.chdir(TRACES)                              # traces opened relative to CWD
    try:
        sys.stdout = io.StringIO()
        # AMR_Story runs main() at import; the first (imported) run is scenario 1.
        STATE["choice"], STATE["scenario"] = SCENARIOS[0]
        import AMR_Story                          # noqa: F401  -> executes scenario 1
        for choice, scen in SCENARIOS[1:]:
            STATE["choice"], STATE["scenario"] = choice, scen
            AMR_Story.main()
    finally:
        sys.stdout = real_stdout
        os.chdir(cwd)

    per_check = microbenchmark_safety()
    DG.safety_checking = _orig_sc
    DG.DM_generation = _orig_dm

    with open(os.path.join(ROOT, "data", "h1_timings.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["scenario", "cycle", "active_agents", "decisions",
                                          "safety_time_s", "safety_calls", "decision_time_s"])
        w.writeheader(); w.writerows(ROWS)

    print(f"{'scenario':12s} {'cycles':>6s} {'mean active':>11s} {'mean dec':>9s} "
          f"{'mean safety(s)':>15s} {'mean decision(s)':>17s}")
    for _, scen in SCENARIOS:
        rs = [r for r in ROWS if r["scenario"] == scen]
        if not rs:
            continue
        ma = sum(r["active_agents"] for r in rs) / len(rs)
        md = sum(r["decisions"] for r in rs) / len(rs)
        ms = sum(float(r["safety_time_s"]) for r in rs) / len(rs)
        mt = sum(float(r["decision_time_s"]) for r in rs) / len(rs)
        print(f"{scen:12s} {len(rs):6d} {ma:11.2f} {md:9.2f} {ms:15.3e} {mt:17.4f}")
    if per_check is not None:
        print(f"\nIsolated safety_checking cost (mean of 100000 calls): {per_check:.3e} s per check")
    print("wrote data/h1_timings.csv")


if __name__ == "__main__":
    main()
