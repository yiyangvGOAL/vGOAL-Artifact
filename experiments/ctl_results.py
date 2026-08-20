#!/usr/bin/env python3
"""End-to-end CTL + IC3 verification of the warehouse case study.

Runs nuXmv on the frozen transition system of the three-agent warehouse
(`model-checking/generated/test1.smv`, 259 semantic states / 352 transitions)
and writes the raw checker output plus the wall-clock time to
`data/ctl_results.txt`.

Properties checked (see model-checking/generated/nuxmv_commands.cmd):
  * CTLSPEC  AG (crashed | all-agents-safe)          -- global safety
  * CTLSPEC  AG (no-error -> EF final)                -- no deadlock
  * INVARSPEC (same safety), discharged by IC3        -- check_invar_ic3

Set NUXMV below to your nuXmv 2.1.0 binary, then run from the repo root:
    python3 experiments/ctl_results.py
"""
import os
import subprocess
import time

# --- configure this to your local nuXmv 2.1.0 binary -------------------------
NUXMV = os.environ.get("NUXMV",
                       "/Users/yiyang/Downloads/nuXmv-2.1.0-macos-universal/bin/nuXmv")
# -----------------------------------------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GEN = os.path.join(ROOT, "model-checking", "generated")
CMD = os.path.join(GEN, "nuxmv_commands.cmd")
OUT = os.path.join(ROOT, "data", "ctl_results.txt")

# Additional multi-agent / coordination properties, checked with `check_ctlspec -p`.
# The boolean property variables pN are defined in generated/Specifications1.txt;
# for the warehouse model: docked(0) = Agent1:p33, Agent2:p75, Agent3:p121;
# delivered(0) = Agent1:p36. Location 0 (the delivery destination) is a shared
# exclusive resource mediated by the coordinator's reservation protocol.
EXTRA_PROPERTIES = [
    ("mutual exclusion at the shared destination dock "
     "(coordination via communication)",
     "AG !((p33 & p75) | (p33 & p121) | (p75 & p121))"),
    ("reachability: a delivery can still be completed",
     "EF p36"),
]


def main():
    if not os.path.exists(NUXMV):
        raise SystemExit(f"nuXmv not found at {NUXMV}; set the NUXMV env var or edit this script.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    header = ("# model: model-checking/generated/test1.smv "
              "(AMR01, 259 semantic states / 352 transitions)\n"
              "# commands: nuxmv_commands.cmd "
              "(check_ctlspec ; build_boolean_model ; check_invar_ic3)\n\n")
    t0 = time.time()
    proc = subprocess.run([NUXMV, "-source", CMD], cwd=GEN,
                          capture_output=True, text=True)
    dt = time.time() - t0
    body = proc.stdout + proc.stderr

    # additional multi-agent / coordination properties
    extra_cmd = ('set on_failure_script_quits 1\nread_model -i "test1.smv"\ngo\n'
                 + "".join(f'check_ctlspec -p "{spec}"\n' for _, spec in EXTRA_PROPERTIES)
                 + "quit\n")
    extra_path = os.path.join(GEN, "_extra_props.cmd")
    with open(extra_path, "w") as f:
        f.write(extra_cmd)
    proc2 = subprocess.run([NUXMV, "-source", extra_path], cwd=GEN,
                           capture_output=True, text=True)
    extra_body = proc2.stdout + proc2.stderr
    os.remove(extra_path)

    with open(OUT, "w") as f:
        f.write(header)
        f.write(body)
        f.write(f"\nWall-clock time for CTL + IC3 model checking: {dt:.3f} s\n")
        f.write("\n# Additional multi-agent / coordination properties:\n")
        for desc, spec in EXTRA_PROPERTIES:
            f.write(f"#   {desc}\n#     {spec}\n")
        f.write("\n" + extra_body)

    for line in body.splitlines():
        if "is true" in line or "is false" in line:
            print(line[:90] + (" ..." if len(line) > 90 else ""))
    print("-- additional coordination properties --")
    for line in extra_body.splitlines():
        if "is true" in line or "is false" in line:
            print(line[:90] + (" ..." if len(line) > 90 else ""))
    print(f"\nWall-clock time for CTL + IC3 model checking: {dt:.3f} s")
    print(f"wrote {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
