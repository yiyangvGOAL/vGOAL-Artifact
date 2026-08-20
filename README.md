# vGOAL — Reproducibility Artifact

Reproducibility artifact for the paper

> **vGOAL: A Logic-Based Agent Programming Language Unifying Execution and
> Verification Through Formal Semantics.**

vGOAL is a logic-based (BDI-style) multi-agent programming language whose
execution behaviour and verification model are derived from a *single* formal
semantics: a stratified inductive **least-fixpoint** interpretation of five
ordered rule sets (Knowledge → Decisions → Outcomes → Sent → Events). Because
execution and verification share this semantic core, (i) safety is enforced
*inside* the reasoning cycle at runtime, and (ii) the transition system used for
CTL model checking is exactly the set of reachable *semantic states*, merged by
semantic determinism.

This artifact contains everything needed to reproduce the two experiments and
the end-to-end CTL verification reported in the evaluation section.

---

## What maps to what in the paper

| Paper item | What it shows | Reproduce with | Output |
|---|---|---|---|
| **Table 3** (runtime active safety) | safety check is ~µs vs. a ~0.2 s reasoning cycle | `python3 experiments/h1_timings.py` | `data/h1_timings.csv` |
| **Table 4** (counterfactual) | same safety guarantee costs ≈5×10⁵× more via online model checking | `python3 experiments/h1_timings.py` | `data/h1_counterfactual.csv` |
| **§ End-to-End Verification** (CTL + IC3 + coordination) | `AG(safety)`, `AG(no-error→EF final)`, IC3 invariant, dock **mutual exclusion**, delivery reachability all hold | `python3 experiments/ctl_results.py` | `data/ctl_results.txt` |
| **§ Cross-implementation agreement** | interpreter and model generator derive identical properties on 2,010 belief bases | `python3 experiments/differential_test.py` | (console; exit 0 = all agree) |
| **Fig. 4a** (semantic state saturation) | distinct states saturate at 32 / 109 / 259 (1/2/3 agents) | `python3 experiments/h2_saturation.py` | `data/h2_states.csv` |
| **Fig. 4b** (model generation cost) | state-merged cost bounded; history-distinct grows with execution length | `python3 experiments/h2_saturation.py` | `data/h2_costs.csv` |
| **Table 5** (second case study) | independent-robots family; 2^(N+1) states, generality of the approach | `python3 experiments/h2_second_case.py` | `data/h2_multiagent.csv` |
| Figures 4a/4b (the PNGs) | plots of the two CSVs | `python3 figures/make_figures.py` | `figures/state.png`, `figures/execution.png` |

The CSV/PNG files checked in under `data/` and `figures/` are the exact outputs
used in the paper; re-running the scripts overwrites them with fresh runs (state
counts are deterministic; timings vary with the machine).

---

## Layout

```
vgoal-jaamas-artifact/
├── model-checking/          # semantic transition-system generator + model-checker interfaces
│   ├── TS_Generation.py     #   the least-fixpoint core (Definition 3 transition system)
│   ├── DTMC_Generation.py   #   outcome probabilities (used only by the future-work PCTL path)
│   ├── Interface_NuSMV.py   #   emit the nuXmv model (.smv) + command script
│   ├── Interface_Storm.py   #   emit the Storm/PRISM model (future work)
│   ├── SMVVerify.py, translate.py, FindPath.py, SEMANTICS_MAP.md
│   ├── programs/            #   the vGOAL programs (case studies)
│   │   ├── AMR01.py         #     3-AMR warehouse — the paper's case study
│   │   ├── demo_MultiAgent.py, demo_Case.py
│   └── generated/           #   frozen generated model for the CTL experiment
│       ├── test1.smv        #     nuXmv model of AMR01 (259 states / 352 transitions)
│       ├── nuxmv_commands.cmd, Specifications1.txt, Info1.txt
├── interpreter/             # offline vGOAL interpreter (executor), reproducible without robots
│   ├── Interpreter.py       #   reasoning cycle + runtime safety_checking
│   ├── AMR_Story.py         #   the three-agent warehouse story (error-free / non-fatal / fatal)
│   ├── New_01.py, AMR_Spec2.py, THREE_AGENT_STORY_NOTES.md
│   └── traces/              #   pre-recorded sensor traces (STORY_*.txt, MG_*.txt)
├── experiments/
│   ├── h1_timings.py        # → data/h1_timings.csv, data/h1_counterfactual.csv (Tables 3, 4)
│   ├── h2_saturation.py     # → data/h2_states.csv, data/h2_costs.csv   (Fig. 4)
│   ├── h2_second_case.py    # → data/h2_multiagent.csv  (Table 5, generality)
│   ├── ctl_results.py       # → data/ctl_results.txt  (End-to-End Verification + coordination)
│   └── differential_test.py # interpreter vs generator agree on the semantic core (2,010 cases)
├── figures/
│   ├── make_figures.py      # CSV → state.png / execution.png
│   ├── state.png, execution.png
├── data/                    # CSVs + frozen model outputs (the numbers behind the paper)
└── future-work/             # PCTL / Storm artifacts — NOT part of this paper's evaluation
    ├── test1.pm             #   Storm/PRISM DTMC of AMR01
    └── PCTL.py              #   stormpy PCTL script
```

---

## Requirements

Developed on macOS (Apple Silicon). The CTL evaluation in this paper is pure
Python plus two small third-party packages:

| Component | Version | Needed for |
|---|---|---|
| Python | **3.11 or 3.12** (tested on 3.11) | everything |
| `python-sat` (`pysat`) | any recent | the interpreter's optional SAT self-check |
| `matplotlib` | any recent | regenerating the figures |
| **nuXmv** | **2.1.0** | the CTL / IC3 experiment (`ctl_results.py`) |

```bash
python3 -m pip install python-sat matplotlib
```

Install nuXmv from <https://nuxmv.fbk.eu> and point `experiments/ctl_results.py`
(variable `NUXMV`) at its binary.

The semantic core, the interpreter, and all four experiment scripts are
version-agnostic and run on any current CPython 3 (verified on 3.9 and 3.11,
identical results). We recommend **3.11 or 3.12**; Python 3.14 is not yet
recommended because much of the scientific-Python wheel ecosystem does not
target it.

> **Scope note.** The paper evaluates **CTL** model checking only. The
> probabilistic (PCTL) path (`future-work/`, `Interface_Storm.py`,
> `DTMC_Generation.py`) and the interpreter's SAT self-check are **not** part of
> this paper's claims; they are included for completeness and for the
> future-work direction. That path is the *only* component tied to Python 3.9,
> because it needs the prebuilt CPython-3.9 `stormpy`/`pycarl` extensions, which
> are *not* bundled here — see the paper's future-work discussion.

---

## One-command reproduction

From the repository root:

```bash
python3 experiments/h1_timings.py       # Table 3   -> data/h1_timings.csv
python3 experiments/h2_saturation.py    # Fig. 4    -> data/h2_states.csv, data/h2_costs.csv
python3 figures/make_figures.py         # Fig. 4    -> figures/state.png, figures/execution.png
python3 experiments/ctl_results.py      # CTL + IC3 -> data/ctl_results.txt   (needs nuXmv)
```

Expected headline numbers (state counts are exact; timings are machine-dependent):

* **Table 3** — per safety check ≈ `4×10⁻⁷ s`; per reasoning cycle ≈ `0.15–0.26 s`.
* **Table 4** — the same safety guarantee via online model checking costs ≈ `5×10⁵×` more than the intrinsic check.
* **Differential test** — 2,010 / 2,010 belief bases give identical derivations across the two implementations.
* **Fig. 4a** — distinct semantic states saturate at **32 / 109 / 259** for 1 / 2 / 3 agents.
* **Fig. 4b** — state-merged generation cost levels off after saturation; history-distinct grows with the number of goals.
* **Table 5** — independent-robots family scales as `2^(N+1)` (8 agents → 512 states in < 0.1 s).
* **CTL** — safety, no-deadlock, IC3 invariant, dock **mutual exclusion**, and delivery reachability all evaluate to **true**.

---

## License

Released under the MIT License (see `LICENSE`).
