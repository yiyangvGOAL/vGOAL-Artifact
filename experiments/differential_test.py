#!/usr/bin/env python3
"""Differential test of the shared semantic core (empirical support for Theorem 1).

vGOAL's central claim is that execution and verification are derived from the
*same* semantics. The executor (interpreter/Interpreter.py) and the
verification-model generator (model-checking/TS_Generation.py) are two
independent implementations of the stratified least-fixpoint semantics. If the
claim holds, they must derive the *same* substate properties from the same
belief base under the same knowledge base.

This script feeds a large battery of belief bases (randomized subsets over the
warehouse domain, plus focused corner cases) to both implementations'
`state_property_generation` and checks that the derived property sets are
identical. Any disagreement is reported as a counterexample.

Run (from the repo root):
    python3 experiments/differential_test.py
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MC = os.path.join(ROOT, "model-checking")
INTERP = os.path.join(ROOT, "interpreter")
sys.path.insert(0, os.path.join(MC, "programs"))
sys.path.insert(0, MC)

import TS_Generation as TG          # noqa: E402  (verification-model generator)
sys.path.insert(0, INTERP)
import Interpreter as IT            # noqa: E402  (executor)
import AMR01                        # noqa: E402

# shared knowledge base + vocabulary (the warehouse case study)
_, KB, _, _, _, _, _, DOMAIN, CONSTANTS, *_ = AMR01.getvGOAL()

# atom pool for randomized belief bases (mirrors the AMR domain)
POOL = [f"at({p})" for p in range(7)] + \
       ["battery(1)", "battery(2)", "docked(3)", "docked(4)", "docked(5)",
        "assigned(3)", "assigned(4)", "assigned(5)", "holding", "located(charging)",
        "dropped(0)", "delivered(0)", "pick_failure", "drop_failure",
        "dock_failure", "charge_failure", "move_failure",
        "reserved(Agent1,3)", "idle(0)", "idle(1)"]

CORNER_CASES = [
    [], ["at(3)"], ["battery(1)"], ["battery(2)"],
    ["at(3)", "battery(1)", "docked(3)", "assigned(3)"],
    ["at(4)", "battery(1)", "docked(4)", "assigned(4)"],
    ["charge_failure"], ["pick_failure", "holding"],
    ["at(0)", "holding", "battery(2)"], ["at(6)", "battery(1)"],
]


def props(mod, bb):
    """Derived property set from module `mod` for raw belief base `bb`."""
    processed = mod.process_beliefs(bb, CONSTANTS)
    atoms = mod.state_property_generation(processed, KB, DOMAIN, CONSTANTS)
    return frozenset(mod.state_normal_representation(atoms))


def main():
    random.seed(20260820)
    belief_bases = list(CORNER_CASES)
    for _ in range(2000):
        k = random.randint(0, 6)
        belief_bases.append(random.sample(POOL, k))

    agree = 0
    mismatches = []
    for bb in belief_bases:
        a = props(TG, bb)
        b = props(IT, bb)
        if a == b:
            agree += 1
        else:
            mismatches.append((bb, sorted(a - b), sorted(b - a)))

    n = len(belief_bases)
    print(f"Differential test: TS_Generation vs Interpreter (least-fixpoint derivation)")
    print(f"  belief bases tested : {n}")
    print(f"  identical derivation: {agree}/{n}")
    print(f"  disagreements       : {len(mismatches)}")
    if mismatches:
        print("\n  first few counterexamples (belief_base | only-in-TS | only-in-Interpreter):")
        for bb, only_tg, only_it in mismatches[:5]:
            print(f"    {bb} | {only_tg} | {only_it}")
        sys.exit(1)
    else:
        print("\n  ALL derivations agree -> the two implementations realize the same "
              "least-fixpoint semantics on this battery.")


if __name__ == "__main__":
    main()
