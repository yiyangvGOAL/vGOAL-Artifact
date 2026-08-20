#!/usr/bin/env python3
"""H2 - Semantic validation of efficient model generation.

Reproduces the data behind the two H2 figures of the paper (Section 6.3):

  * data/h2_states.csv  -- number of DISTINCT reachable semantic states as the
    number of delivery goals per agent increases, for 1/2/3-agent settings,
    under (a) state-merged expansion and (b) history-distinct expansion.
  * data/h2_costs.csv   -- the corresponding model-generation time.

The case study is the warehouse logistics system `AMR01`, parameterized over
the number of worker agents and the goal multiplicity. State merging is the
toolchain's default (semantic determinism, `_find_equal_state`); history-distinct
expansion is obtained by disabling that lookup so every semantically equivalent
state reached via a different execution history is expanded again.

Run (from the repo root):
    python3 experiments/h2_saturation.py
"""
import csv
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "model-checking"))
sys.path.insert(0, os.path.join(ROOT, "model-checking", "programs"))

import translate                     # noqa: E402
import TS_Generation as TG           # noqa: E402
import AMR01                         # noqa: E402

WORKERS = ["Agent1", "Agent2", "Agent3"]
RESERVED = {"Agent1": "reserved(Agent1,3)",
            "Agent2": "reserved(Agent2,4)",
            "Agent3": "reserved(Agent3,5)"}

GOALS = list(range(1, 16))           # 1..15 delivery goals per agent
AGENTS = [1, 2, 3]
UNFOLD_CAP = 200000                  # abort history-distinct runs beyond this many states


def build(n_workers, goal_mult):
    """Return system_generation arguments for AMR01 restricted to `n_workers`
    worker agents, each carrying `goal_mult` delivery goals."""
    (Agents, Knowledge, Decisions, Outcomes, Effects, Sent, Events,
     domain, constants, dummy_agents, prior_beliefs,
     FFM, SFM, safety, FFM2, errp, prob) = AMR01.getvGOAL()
    keep = set(WORKERS[:n_workers])
    agents = []
    for ag in Agents:
        if ag.name in dummy_agents:                       # the Resource coordinator
            ag.belief_base = [b for b in ag.belief_base if not b.startswith("reserved(")] + \
                             [RESERVED[w] for w in WORKERS[:n_workers]]
            agents.append(ag)
        elif ag.name in keep:
            if ag.goals:
                ag.goals = [ag.goals[0]] * goal_mult
            agents.append(ag)
    domain = dict(domain)
    domain["D2"] = WORKERS[:n_workers]
    return (agents, Knowledge, Decisions, Outcomes, translate.transform_effects(Effects),
            Sent, Events, domain, constants, dummy_agents, prior_beliefs, FFM, SFM)


_ORIG_FIND = TG._find_equal_state


def generate(n_workers, goal_mult, merge):
    """Run one transition-system generation; return (n_states, seconds) or
    (None, seconds) if a history-distinct run exceeds UNFOLD_CAP."""
    args = build(n_workers, goal_mult)
    if merge:
        TG._find_equal_state = _ORIG_FIND
    else:
        n = {"c": 0}

        def no_merge(_state):
            n["c"] += 1
            if n["c"] > UNFOLD_CAP:
                raise RuntimeError("UNFOLD_CAP exceeded")
            return None                                   # never merge -> history-distinct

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
    states_rows, costs_rows = [], []
    for n in AGENTS:
        for m in GOALS:
            ms, mt = generate(n, m, merge=True)
            us, ut = generate(n, m, merge=False)
            capped = us is None
            states_rows.append({"n_agents": n, "goals": m,
                                 "merged_states": ms,
                                 "unfold_states": ("" if capped else us)})
            costs_rows.append({"n_agents": n, "goals": m,
                               "merged_time_s": round(mt, 4),
                               "unfold_time_s": round(ut, 4),
                               "unfold_capped": int(capped)})
            us_disp = ">CAP" if capped else str(us)
            print(f"n_agents={n} goals={m:2d} | merged {ms:5d} states {mt:6.3f}s "
                  f"| unfold {us_disp:>7s} states {ut:7.3f}s")

    with open(os.path.join(ROOT, "data", "h2_states.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["n_agents", "goals", "merged_states", "unfold_states"])
        w.writeheader(); w.writerows(states_rows)
    with open(os.path.join(ROOT, "data", "h2_costs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["n_agents", "goals", "merged_time_s", "unfold_time_s", "unfold_capped"])
        w.writeheader(); w.writerows(costs_rows)
    print("\nwrote data/h2_states.csv and data/h2_costs.csv")


if __name__ == "__main__":
    main()
