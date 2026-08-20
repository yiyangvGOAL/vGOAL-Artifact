#!/usr/bin/env python3
"""H2, second case study - scaling in the number of agents (generality check).

The warehouse study (h2_saturation.py) varies the number of *goals* under tight
coordination. This second, structurally different case varies the number of
*agents*: N independent delivery robots on a shared corridor (no communication),
mirroring `model-checking/programs/demo_MultiAgent.py`. It shows that the
saturation/merging behaviour is not specific to the coordinated warehouse, and
exercises the toolchain at larger agent counts.

For each N it builds the transition system with state-merging (default) and with
history-distinct expansion, recording distinct states and generation time.

Output: data/h2_multiagent.csv
Run (from the repo root):
    python3 experiments/h2_second_case.py
"""
import csv
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "model-checking"))
import TS_Generation as TG          # noqa: E402

AGENTS = list(range(1, 9))          # 1..8 independent robots
UNFOLD_CAP = 300000


def build(n):
    """N independent delivery robots on a corridor 0..N (from demo_MultiAgent)."""
    locations = [str(i) for i in range(n + 1)]
    robots = [(f"R{i+1}", i + 1, i) for i in range(n)]   # start i+1 -> target i
    Knowledge = ["move_failure implies fatal"] + [f"at({loc}) implies safe" for loc in locations]
    Decisions = ["forall p. a-goal-at(p) and not at(p) and not fatal implies C(p)"]
    Outcomes = ["forall y. C(x) and at(y) implies move(y,x)",
                "forall y. C(x) and at(y) implies move_fail(y,x)"]
    Sent = []
    Events = ["fatal implies drop allgoals", "fatal implies delete all"]
    Effects = ["{move(y,x) and at(y)} move(y,x) {at(x) and not at(y)}",
               "{move_fail(y,x)} move_fail(y,x) {move_failure}"]
    domain = {"D1": locations}
    constants = locations + ["allother", "all", "_"] + [nm for nm, _, _ in robots]
    agents = []
    for nm, start, target in robots:
        agents.append(TG.Agent(nm, [f"at({start})"], [[f"at({target})"]]))
    import translate
    return (agents, Knowledge, Decisions, Outcomes, translate.transform_effects(Effects),
            Sent, Events, domain, constants, [], [], ["move_failure"], ["move_failure"])


_ORIG_FIND = TG._find_equal_state


def generate(n, merge):
    args = build(n)
    if merge:
        TG._find_equal_state = _ORIG_FIND
    else:
        c = {"n": 0}

        def no_merge(_s):
            c["n"] += 1
            if c["n"] > UNFOLD_CAP:
                raise RuntimeError("cap")
            return None
        TG._find_equal_state = no_merge
    t0 = time.time()
    try:
        res = TG.system_generation(*args)
        return len(res[0]), time.time() - t0
    except RuntimeError:
        return None, time.time() - t0
    finally:
        TG._find_equal_state = _ORIG_FIND


def main():
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    rows = []
    for n in AGENTS:
        ms, mt = generate(n, True)
        us, ut = generate(n, False)
        capped = us is None
        ratio = "" if capped else f"{us/ms:.1f}"
        rows.append({"n_agents": n, "merged_states": ms,
                     "unfold_states": (">CAP" if capped else us),
                     "merged_time_s": round(mt, 4),
                     "unfold_time_s": round(ut, 4),
                     "unfold_over_merged": ratio})
        print(f"n_agents={n} | merged {ms:6d} states {mt:7.3f}s "
              f"| unfold {('>CAP' if capped else str(us)):>8s} states {ut:7.3f}s "
              f"| ratio {ratio}")
    with open(os.path.join(ROOT, "data", "h2_multiagent.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["n_agents", "merged_states", "unfold_states",
                                          "merged_time_s", "unfold_time_s", "unfold_over_merged"])
        w.writeheader(); w.writerows(rows)
    print("\nwrote data/h2_multiagent.csv")


if __name__ == "__main__":
    main()
