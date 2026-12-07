"""Energy against tracking on US06: what a policy can save, and what it pays.

The constant-ceiling sweep of audit group (ii) on the corrected model traces
the cheapest energy reachable at each tracking error; the open ceiling is the
lower bound. The retrained policies of the sweep sit above that frontier.
All host-simulated, noiseless, SOC0 0.80, 12 C, comparable Wh/km.

Reads docs/2026-12-04-fault-injection/part-F01.json (control arm: the
corrected model with no fault installed) and docs/2026-12-04-sac-sweep/*.json.
"""
import glob
import json
import sys; sys.path.insert(0, "paper")
import figstyle as fs

ctrl = json.load(open("docs/2026-12-04-fault-injection/part-F01.json"))["control"]
rule = ctrl["REP"]["rule_us06"]
ref = rule["eq_wh_per_km"]
pct = lambda wh: 100.0 * (wh / ref - 1.0)

ceil = sorted(((int(k.split()[1]), v) for k, v in ctrl["II"]["rows"].items()
               if k.startswith("ceiling")), key=lambda p: -p[0])
bound = pct(ceil[0][1]["eq_wh_per_km"])          # open ceiling, 250 kW
XMAX = 1.0
front = [(kw, v) for kw, v in ceil if v["rmse"] <= XMAX]
off = [(kw, v) for kw, v in ceil if v["rmse"] > XMAX]

pol = []
for f in sorted(glob.glob("docs/2026-12-04-sac-sweep/*-seed*.json")):
    r = json.load(open(f))
    if "evals" in r:
        e = r["evals"]["us06"]
        pol.append((e["actor_tracking_rmse_mps"],
                    100.0 * (e["actor_eq_wh_per_km"] / e["rule_eq_wh_per_km"] - 1.0)))

fig, ax = fs.figure("col", height=2.7)
ax.set_xscale("log")
ax.set_yscale("symlog", linthresh=1.0, linscale=1.6)
ax.axhline(0, color="black", linewidth=0.6)
ax.axhline(bound, color=fs.C[3], linewidth=0.8, linestyle="--",
           label="lower bound, same motion")
ax.plot([v["rmse"] for _, v in front], [pct(v["eq_wh_per_km"]) for _, v in front],
        label="constant ceiling, no controller", **fs.line(0))
for kw, v in front:
    if kw in (80, 40):
        ax.annotate(f"{kw} kW", (v["rmse"], pct(v["eq_wh_per_km"])),
                    textcoords="offset points", xytext=(3, -10), fontsize=7)
ax.scatter([p[0] for p in pol], [p[1] for p in pol], s=11, marker="s",
           color=fs.C[1], zorder=3, label="retrained learned policies")
ax.scatter([rule["rmse"]], [0.0], s=30, marker="D", facecolor="white",
           edgecolor=fs.C[2], linewidth=1.1, zorder=4, label="rule-based manager")
note = "; ".join(f"{kw} kW: {pct(v['eq_wh_per_km']):+.1f}% at {v['rmse']:.1f} m/s"
                 for kw, v in off).replace("-", "\u2212")
ax.text(0.02, 0.02, "off scale: " + note, transform=ax.transAxes, fontsize=6.5,
        ha="left", va="bottom", color=fs.C[0])
ax.set_xlim(5e-4, XMAX)
ax.set_ylim(-1.0, 20)
ax.set_yticks([-1, -0.5, 0, 0.5, 1, 2, 5, 10, 20])
ax.set_yticklabels(["\u22121", "\u22120.5", "0", "0.5", "1", "2", "5", "10", "20"])
ax.set_xlabel("speed tracking error, RMSE (m/s, log scale)")
ax.set_ylabel("energy minus rule-based (%)")
fig.legend(loc="outside upper center", ncol=2, fontsize=7, handlelength=1.6,
           columnspacing=1.0)
fs.save(fig, "fig-headroom")
