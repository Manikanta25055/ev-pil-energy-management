"""Retraining sweep on the corrected model: learned minus rule-based energy
for each of the 23 retrained policies on each of the four cycles.

Each point is one seed on one cycle (host-simulated, comparable Wh/km).
Reads docs/2026-12-04-sac-sweep/*-seed*.json; the gap is recomputed on Wh/km
as in scripts/summarise_sac_sweep.py.
"""
import glob
import json
import sys; sys.path.insert(0, "paper")
import figstyle as fs

CYCLES = (("wltc3b", "WLTC 3b"), ("udds", "UDDS"), ("hwfet", "HWFET"), ("us06", "US06"))
ORDER = (("base", "original"), ("long", "3x\ntraining"), ("lr1e-4", "learning\nrate 1e-4"),
         ("gamma0.9", "discount\n0.9"), ("ent0.01", "entropy\n0.01"),
         ("comfort2", "2x shed\nprice"), ("wide", "256-256\nnetwork"))

runs = [json.load(open(f)) for f in sorted(glob.glob("docs/2026-12-04-sac-sweep/*-seed*.json"))]
runs = [r for r in runs if "evals" in r]
gap = lambda e: 100.0 * (e["actor_eq_wh_per_km"] / e["rule_eq_wh_per_km"] - 1.0)

fig, ax = fs.figure("col", height=2.3)
for k, (c, lab) in enumerate(CYCLES):
    xs, ys = [], []
    for i, (cfg, _) in enumerate(ORDER):
        for r in runs:
            if r["config"] == cfg:
                xs.append(i + (k - 1.5) * 0.16)
                ys.append(gap(r["evals"][c]))
    ax.scatter(xs, ys, s=9, marker=fs.MARKERS[k], color=fs.C[k], label=lab, zorder=3,
               linewidths=0.4)
ax.axhline(0, color="black", linewidth=0.6)
ax.set_xticks(range(len(ORDER)))
ax.set_xticklabels([n for _, n in ORDER], fontsize=7)
ax.tick_params(axis="x", length=0)
ax.set_ylabel("learned minus rule-based energy (%)")
ax.set_ylim(-1, 17)
fig.legend(loc="outside upper center", ncol=4, fontsize=7, handletextpad=0.2, columnspacing=1.0)
fs.save(fig, "fig-sac-sweep")
