# vGOAL Semantics ↔ Code Correspondence

This document maps the formal semantics of vGOAL (as presented in the JAAMAS
paper *"vGOAL: A Logic-Based Agent Programming Language Unifying Execution and
Verification Through Formal Semantics"*) to its reference implementation in
[`TS_Generation.py`](TS_Generation.py). It is intended for reviewers and
collaborators who want to check that the transition-system generator faithfully
realises the paper's stratified inductive least-fixpoint semantics.

All correspondences below are **behaviour-preserving**: the code was aligned with
the theory through renaming, extraction, and documentation only — every step was
gated by a label-independent regression check on the AMR01 (259 states / 352
transitions) and single-agent demo cases, and the generated transition system
(including state numbering) is byte-identical to before the alignment.

---

## 1. Inductive definitions and least fixpoints (Paper §2)

A rule set is an **inductive definition** `R` of rules

```
B_1 ∧ … ∧ B_n → A                                   (Definition 1)
```

interpreted under **least-fixpoint** semantics. Given a fixed *parameter
interpretation* `A` (the inputs `A_0`), the immediate-consequence operator is

```
F_{R,A}(M) = A ∪ { A_head | (B_1 ∧ … ∧ B_n → A_head) ∈ R,
                             and B_1,…,B_n are satisfied in M ∪ A }   (Definition 2)
```

A positive literal `p` is satisfied iff `p ∈ M ∪ A`; a negated literal `¬p`
(permitted only over parameter symbols) iff `p ∉ A`. The **least fixpoint**
`LFP(R, A)` is the limit of `M_0 = ∅`, `M_{i+1} = F_{R,A}(M_i)`. Stratification
over a finite domain guarantees this limit is unique, independent of rule order.

### Core correspondence

| Theory | Code (`TS_Generation.py`) |
|---|---|
| `LFP(R, A)` — least fixpoint (Def. 2) | `least_fixpoint(atoms, fully_instantiated, partial_instantiated, constants)` |
| `F_{R,A}(M)` — one immediate-consequence step | `_immediate_consequence(atoms, rules_to_fire, fully_instantiated, constants)` |
| body test "`B_1,…,B_n` satisfied in `M`" | `pattern_match_at_left_rule(rule, atoms)` |
| head builder `{ A_head \| body satisfied }` | `derivation_at_right_rule(rule)` |
| `Ground(R)` — finite grounding over domain `D` (Def. 6) | `universal_variable_instantiation`, `existential_variable_rule_instantiation`, `separate_rules`, `instantiate_rules` |
| running model `M` (initialised to `A_0`) | the `atoms` accumulator |

> **Legacy alias.** `atoms_derivation` is kept as an alias of `least_fixpoint`
> for backward compatibility.

### How `least_fixpoint` reads as the textbook fixpoint

```python
M = atoms                       # M_0 = A_0 (the parameter interpretation)
# stratum 0: rules whose body mentions only base (parameter) predicates fire once
atoms, newly = _immediate_consequence(atoms, stratum0, fully_instantiated, constants)
# then iterate F over the recursive rules until nothing new is derived
while newly != []:              # fixpoint reached when a pass derives no new atom
    atoms, newly = _immediate_consequence(atoms, partial + fully, fully_instantiated, constants)
return atoms                    # = LFP(R, A)
```

Two semantic subtleties are preserved intentionally:

- **Synchronous operator.** Within one `F` application, *all* rule bodies are
  evaluated against the model as it was at entry (the frozen `atoms`), and only
  then are the derived heads added — this is `F(M)`, not a chained rewrite.
- **Stratified evaluation.** Rules whose body predicates are all base/parameter
  predicates form stratum 0 and fire exactly once; the remaining
  recursively-defined rules are iterated to the fixpoint.

---

## 2. Staged reasoning cycle (Paper §3.3)

Each reasoning cycle evaluates the five ordered rule sets, each as a least
fixpoint, using the *newly derived* atoms `New(R, A) = LFP(R, A) \ A`. For agent
`i` with belief base `B_i` and active goal `G_i[0]`, the parameter interpretation
is `A_0^i = B_i ∪ { a-goal(g) | g ∈ G_i[0] }`.

| Stage | Theory (§3.3) | Code function |
|---|---|---|
| Knowledge | `P = New(Ground(Knowledge), A_0)` | `state_property_generation` |
| Decisions | `D = New(Ground(Decisions), A_0 ∪ P)` | `action_constraints_analysis` |
| Outcomes | `O = New(Ground(Outcomes), A_0 ∪ P ∪ D)` | `action_enableness_analysis` |
| Sent | `S = New(Ground(Sent), A_0 ∪ P ∪ D)` | `communication_analysis` |
| Events | `R = New(Ground(Events), A_0 ∪ P ∪ M^r)` | `event_analysis` |

Reasoning within a stage is deterministic; nondeterminism arises only from
selecting one enabled outcome `o_i ∈ O_i`. The Decisions/Outcomes/Sent/Events
rules are non-recursive, so a single application of `F` already yields the stage
fixpoint.

> ⚠️ **Legacy parameter-name mismatch in `system_generation`.** The rule sets
> arrive under historical parameter names that do *not* match the paper's stage
> names:
>
> | `system_generation` parameter | Paper rule set |
> |---|---|
> | `constraints_of_action_generation` | **Decisions** |
> | `enableness_of_actions` | **Outcomes** |
> | `action_specification` | **Effects** |
> | `sent_message_update` | **Sent** |
> | `event_processing` | **Events** |

---

## 3. State update and the transition system (Paper §3.3)

Once the event results `R_i` and a selected outcome `o_i` are fixed, the
successor semantic state is computed by the deterministic functions `F_1`
(event-driven belief/goal updates: `insert` / `delete` / `adopt` / `drop`) and
`F_2` (effect of the chosen outcome via the guarded rule
`{φ_pre} outcome {φ_post}`), giving `substate_i' = F_2(F_1(substate_i, R_i), o_i)`.

| Theory | Code |
|---|---|
| event update instructions `r ∈ R_i` | outputs of `event_analysis` / `enabled_events_generation` |
| `F_1` (insert/delete/adopt/drop on `(B, G)`) | belief/goal update handling in `system_generation` |
| `F_2` (apply chosen outcome's effect rule) | effect application (`state_transformer` and effect handling) |
| induced transition system `T_vGOAL = (S, Act, →, I, F, AP, L)` (Def. 3) | the `system` / `transitions` built by `system_generation` |
| merging semantically equivalent states (Def. 3 semantic determinism) | `_STATE_INDEX` / `_canon_state` / `_find_equal_state` (O(1) dedup) |

---

## 4. Active safety (Paper §4.1)

Safety checking is *intrinsic* to the Knowledge stage: the derived property set
already contains all safety-relevant predicates.

```
substate_property_i = LFP(Ground(Knowledge), A_0^i)                    (Equation 1)
Safe(B_i, G_i)  ⟺  Safety_i ⊆ substate_property_i                       (Definition 8)
```

| Theory | Code |
|---|---|
| `substate_property_i = LFP(Ground(Knowledge), A_0)` (Eq. 1) | `state_property_generation` (its return value) |
| safety test `Safety_i ⊆ substate_property_i` (Def. 8) | safety-property checks over the derived atoms |

Because safety predicates are evaluated within the same least fixpoint used for
decision derivation, a safe substate can be checked *before* actions are
selected — the proactive one-step lookahead of Definition 9.

---

## 5. Grounding helpers (`Ground(R)`)

The finite grounding of a rule set over the domain `D` (rule form
`∀x. (φ(x) → ψ(x))`, Def. 6) is realised by:

| Function | Role |
|---|---|
| `universal_variable_instantiation` | expand `∀`-quantified variables over the domain |
| `separate_rules` | split ground rules into fully- vs. partially-instantiated |
| `instantiate_rules` | ground a rule set (Decisions/Outcomes/Sent/Events/Effects) |
| `existential_variable_rule_instantiation` | bind a rule's existential variables against the current model `atoms` |
| `predicate_existential_variables_instantiation` | find substitutions matching a predicate against the atoms |

---

## 6. Verifying the correspondence

The regression harness rebuilds the transition system and compares a
label-independent fingerprint (state contents, transitions by endpoint content,
property labelling, final states) against a saved golden reference:

```
PYTHONPATH="$PWD" python3 regression.py check golden.json
```

A passing run guarantees the state set, transition set, and all CTL/PCTL
model-checking results are unchanged — the contract under which every alignment
step in this document was applied.
