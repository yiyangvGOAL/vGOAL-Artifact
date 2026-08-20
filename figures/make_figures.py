#!/usr/bin/env python3
"""Regenerate the two H2 figures (Section 6.3) from the CSV data.

  figures/state.png      <- data/h2_states.csv  (semantic-state saturation)
  figures/execution.png  <- data/h2_costs.csv   (model-generation cost)

Run (from the repo root, after experiments/h2_saturation.py):
    python3 figures/make_figures.py
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt      # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")

AGENT_COLORS = {1: "#1f77b4", 2: "#d62728", 3: "#2ca02c"}


def load(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def fig_states():
    rows = load(os.path.join(DATA, "h2_states.csv"))
    fig, ax = plt.subplots(figsize=(5.2, 4.0))
    for n in (1, 2, 3):
        g = [int(r["goals"]) for r in rows if int(r["n_agents"]) == n]
        s = [int(r["merged_states"]) for r in rows if int(r["n_agents"]) == n]
        ax.plot(g, s, marker="o", ms=4, color=AGENT_COLORS[n], label=f"{n} agent(s)")
        ax.annotate(f"{s[-1]}", (g[-1], s[-1]), textcoords="offset points",
                    xytext=(4, 2), fontsize=8, color=AGENT_COLORS[n])
    ax.set_xlabel("Number of delivery goals per agent")
    ax.set_ylabel("Distinct reachable semantic states")
    ax.set_title("Semantic state saturation")
    ax.grid(True, alpha=0.3)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "state.png"), dpi=200)
    print("wrote figures/state.png")


def fig_cost():
    rows = load(os.path.join(DATA, "h2_costs.csv"))
    fig, ax = plt.subplots(figsize=(5.2, 4.0))
    for n in (1, 2, 3):
        g = [int(r["goals"]) for r in rows if int(r["n_agents"]) == n]
        mt = [float(r["merged_time_s"]) for r in rows if int(r["n_agents"]) == n]
        ut = [float(r["unfold_time_s"]) for r in rows if int(r["n_agents"]) == n]
        ax.plot(g, ut, marker="^", ms=4, ls="--", color=AGENT_COLORS[n],
                label=f"{n} agent(s), history-distinct")
        ax.plot(g, mt, marker="o", ms=4, ls="-", color=AGENT_COLORS[n],
                label=f"{n} agent(s), state-merged")
    ax.set_xlabel("Number of delivery goals per agent")
    ax.set_ylabel("Model generation time (s)")
    ax.set_title("Model generation cost")
    ax.grid(True, alpha=0.3)
    ax.legend(frameon=False, fontsize=7, ncol=1)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "execution.png"), dpi=200)
    print("wrote figures/execution.png")


if __name__ == "__main__":
    fig_states()
    fig_cost()
