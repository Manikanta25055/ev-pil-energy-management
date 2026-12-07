"""Sensitivity of the ranking to the plant: learned minus rule-based energy
in every plant variant, cycle and ambient temperature that was run.

98 runs, host-simulated; the controllers keep the nominal model while the
plant varies. Reads docs/2026-10-14-plant-sensitivity.json (12 C, US06 and
HWFET), docs/2026-12-05-revision/fixed-cd-sensitivity.json (drag fixed at the
published 0.29) and docs/2026-12-05-revision/ambient-{0,5,25}.json.
"""
import json
import sys; sys.path.insert(0, "paper")
import figstyle as fs

SETS = (("docs/2026-10-14-plant-sensitivity.json", "12 °C, fitted drag"),
        ("docs/2026-12-05-revision/fixed-cd-sensitivity.json", "12 °C, published drag"),
        ("docs/2026-12-05-revision/ambient-0.json", "0 °C"),
        ("docs/2026-12-05-revision/ambient-5.json", "5 °C"),
        ("docs/2026-12-05-revision/ambient-25.json", "25 °C"))
VAR = (("nominal", "nominal"), ("c_rr published 0.00878", "published rolling coeff."),
       ("rotational factor 0", "no rotating mass"), ("drivetrain eta -0.03", "efficiency −0.03"),
       ("drivetrain eta +0.03", "efficiency +0.03"), ("regen ceiling x0.8", "regen. ceiling ×0.8"),
       ("regen ceiling x1.2", "regen. ceiling ×1.2"))

fig, ax = fs.figure("col", height=2.4)
n = 0
for k, (path, lab) in enumerate(SETS):
    rows = json.load(open(path))["rows"]
    n += len(rows)
    for r in rows:
        assert r["variant"] in dict(VAR), r["variant"]
    ys = [[v for v, _ in VAR].index(r["variant"]) + (k - 2) * 0.13 for r in rows]
    ax.scatter([r["diff_pct"] for r in rows], ys, s=9, marker=fs.MARKERS[k],
               color=fs.C[k], label=lab, zorder=3, linewidths=0.4)
assert n == 98, n
ax.axvline(0, color="black", linewidth=0.6)
ax.set_yticks(range(len(VAR)))
ax.set_yticklabels([s for _, s in VAR])
ax.invert_yaxis()
ax.set_xlim(-0.1, 2.6)
ax.set_xlabel("learned minus rule-based energy (%)")
ax.legend(loc="lower right", fontsize=7, handletextpad=0.2)
fs.save(fig, "fig-sensitivity")
