"""Pool the SAC retraining sweep.

    PYTHONPATH="src:." python3 scripts/summarise_sac_sweep.py

Selection follows the week-11 rule: the run with the lowest validation
(HWFET) gap to the rules is the one taken to the board, chosen without
looking at US06. Writes docs/2026-12-04-sac-sweep/summary.json; the figure is drawn by
paper/figures/make_fig-sac-sweep.py.
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np

D = Path("docs/2026-12-04-sac-sweep")
CYCLES = ("wltc3b", "udds", "hwfet", "us06")
ORDER = ("base", "long", "lr1e-4", "gamma0.9", "ent0.01", "wide", "comfort2")


def main() -> int:
    runs = [json.loads(Path(f).read_text())
            for f in sorted(glob.glob(str(D / "*-seed*.json")))]
    runs = [r for r in runs if "evals" in r]   # skip the board-run record
    # Early runs stored the gap on total Wh; recompute every gap on Wh/km of
    # the comparable scale, the paper's measure, from the stored values.
    for r in runs:
        for e in r["evals"].values():
            e["gap_pct"] = 100.0 * (e["actor_eq_wh_per_km"]
                                    / e["rule_eq_wh_per_km"] - 1.0)
    by_cfg: dict[str, list] = {}
    for r in runs:
        by_cfg.setdefault(r["config"], []).append(r)
    table = {}
    for cfg in ORDER:
        rs = by_cfg.get(cfg, [])
        if not rs:
            continue
        table[cfg] = {
            "n": len(rs),
            "settings": rs[0]["settings"],
            "params": rs[0]["cost"].get("params") if isinstance(
                rs[0]["cost"], dict) else None,
            **{c: {"mean_gap_pct": float(np.mean([r["evals"][c]["gap_pct"]
                                                  for r in rs])),
                   "min_gap_pct": float(np.min([r["evals"][c]["gap_pct"]
                                                for r in rs])),
                   "max_gap_pct": float(np.max([r["evals"][c]["gap_pct"]
                                                for r in rs]))}
               for c in CYCLES},
        }
    all_gaps = [r["evals"][c]["gap_pct"] for r in runs for c in CYCLES]
    beat = [(r["config"], r["seed"], c, r["evals"][c]["gap_pct"])
            for r in runs for c in CYCLES if r["evals"][c]["gap_pct"] < 0]
    deployable = [r for r in runs if r["config"] != "wide"]
    best = min(deployable, key=lambda r: r["evals"]["hwfet"]["gap_pct"])
    w11 = json.loads(Path("docs/week11-sac-corrected.json").read_text())
    w11_gaps = [r["gap_to_rule_pct"] for r in w11["rows"]
                if r["arm"] == "without-forecast"]
    out = {
        "n_runs": len(runs), "configs": table,
        "runs_better_than_rules_on_any_cycle": beat,
        "n_cycle_scores": len(all_gaps),
        "n_cycle_scores_below_rules": len(beat),
        "median_gap_pct": float(np.median(all_gaps)),
        "gap_measure": "100*(learned/rules - 1) on comparable Wh/km",
        "within_tracking": [(r["config"], r["seed"], c, r["evals"][c]["gap_pct"],
                             r["evals"][c]["actor_tracking_rmse_mps"])
                            for r in runs for c in CYCLES
                            if r["evals"][c]["gap_pct"] < 0],
        "selected_for_board": {"config": best["config"], "seed": best["seed"],
                               "actor": best["actor"],
                               "evals": best["evals"]},
        "week11_hwfet_gaps_pct": w11_gaps,
        "provenance": "host-simulated, corrected plant",
    }
    (D / "summary.json").write_text(json.dumps(out, indent=1, default=float))

    # The figure is drawn by paper/figures/make_fig-sac-sweep.py.
    print(json.dumps({k: out[k] for k in (
        "n_runs", "n_cycle_scores", "n_cycle_scores_below_rules",
        "median_gap_pct", "runs_better_than_rules_on_any_cycle")}, indent=1))
    print("selected:", out["selected_for_board"]["config"],
          out["selected_for_board"]["seed"],
          {c: round(v["gap_pct"], 2)
           for c, v in out["selected_for_board"]["evals"].items()})
    for cfg, t in table.items():
        print(f"{cfg:9s} n={t['n']} " + " ".join(
            f"{c}={t[c]['mean_gap_pct']:+.2f}" for c in CYCLES))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
