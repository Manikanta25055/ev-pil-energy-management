"""Rule-based against learned energy management on the target: paired
difference per condition, three noise draws each (corrected campaign).

Reads docs/2026-12-05-revision/reanalysis.json (analysed set).
"""
import json
import sys; sys.path.insert(0, "paper")
import figstyle as fs

LAB = {"driving_condition/urban": "Urban (UDDS)", "driving_condition/highway": "Highway (HWFET)",
       "driving_condition/aggressive_mixed": "Nominal (US06)", "road_grade/uphill": "Uphill 0.03 rad",
       "road_grade/downhill": "Downhill 0.03 rad", "battery_state/high": "SOC 0.85",
       "battery_state/medium": "SOC 0.55", "battery_state/low": "SOC 0.25",
       "sensor_noise/elevated": "Noise 3x", "sensor_noise/severe": "Noise 10x",
       "driver_aggression/brisk": "Driver 1.25", "driver_aggression/aggressive": "Driver 1.5"}

rows = json.load(open("docs/2026-12-05-revision/reanalysis.json"))["analysed"]["rows"]
rows = sorted(rows, key=lambda r: r["mean"])
fig, ax = fs.figure("col", height=2.7)
ys = range(len(rows))
ax.barh(list(ys), [r["mean"] for r in rows], height=0.6, color=fs.C[0], alpha=0.35,
        edgecolor=fs.C[0], linewidth=0.6, label="mean of three draws")
for y, r in zip(ys, rows):
    ax.scatter(r["diffs"], [y] * len(r["diffs"]), s=10, color=fs.C[1], zorder=3,
               label="single draw" if y == 0 else None)
ax.axvline(0, color="black", linewidth=0.6)
ax.set_yticks(list(ys))
ax.set_yticklabels([LAB.get(r["cell"], r["cell"]) for r in rows])
ax.set_xlabel("learned minus rule-based energy (%)")
ax.text(0.98, 0.02, "learned uses more energy  →", transform=ax.transAxes,
        ha="right", va="bottom", fontsize=8)
ax.legend(loc="center right")
fs.save(fig, "fig-ems-comparison")
