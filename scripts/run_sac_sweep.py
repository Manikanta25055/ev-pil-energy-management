"""Retrain the SAC energy manager on the corrected plant under several tunings.

The corrected campaign found the learned policy worse than the rules. A
reviewer can fairly ask whether that is a property of the problem or of one
badly tuned training run. This trains one (config, seed) pair per call on the
corrected plant, with the deployed no-forecast arm, and scores it on every
control cycle against the rule-based manager on the comparable energy scale.

Seeds start at 10 so none repeats a seed of the week-11 retraining (0-4).

    PYTHONPATH="src:." python3 scripts/run_sac_sweep.py --config base --seed 10

One JSON per run goes to docs/2026-12-04-sac-sweep/, one actor to
data/actors/sweep/. scripts/summarise_sac_sweep.py pools them.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402

from evpil.forecast import _openmp        # noqa: E402,F401  (import-order guard)

from evpil.control.actor import Actor, from_sb3  # noqa: E402
from evpil.control.cycles import CONTROL_SPLIT, load_cycle  # noqa: E402
from evpil.control.env import EnergyManagementEnv, RewardWeights  # noqa: E402
from evpil.control.rule_ems import RuleParams, rule_action  # noqa: E402
from evpil.control.sac_policy import actor_policy  # noqa: E402
from evpil.control.sim import simulate  # noqa: E402
from scripts.identify_params import params_from_json  # noqa: E402

# Each tuning changes one thing against the week-11 setting, so a change in
# the result is attributable. "wide" breaks the on-chip memory budget and is
# a host-only upper bound, not a deployable controller.
CONFIGS: dict[str, dict] = {
    "base":     dict(),
    "long":     dict(steps=600_000),
    "lr1e-4":   dict(learning_rate=1e-4),
    "gamma0.9": dict(gamma=0.9),
    "ent0.01":  dict(ent_coef=0.01),
    "wide":     dict(net_arch=[256, 256]),
    "comfort2": dict(comfort_per_wh=2.0),
    # Added 2026-12-05 for the review: the tracking-penalty weight (5.0)
    # was never varied, and a reviewer suggested it as a cause of the deficit.
    "track0.5": dict(tracking_per_m2s2=2.5),
    "track2":   dict(tracking_per_m2s2=10.0),
}
EVAL_CYCLES = ("wltc3b", "udds", "hwfet", "us06")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True, choices=sorted(CONFIGS))
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--params", default="data/i3_params.json")
    ap.add_argument("--episode-steps", type=int, default=300)
    ap.add_argument("--soc0", type=float, default=0.80)
    ap.add_argument("--t-ambient", type=float, default=12.0)
    ap.add_argument("--out-dir", default="docs/2026-12-04-sac-sweep")
    ap.add_argument("--actor-dir", default="data/actors/sweep")
    ap.add_argument("--steps", type=int, default=None,
                    help="override the config's step count (smoke tests)")
    args = ap.parse_args()

    import torch
    torch.set_num_threads(1)
    from stable_baselines3 import SAC

    cfg = {"steps": 200_000, "learning_rate": 3e-4, "gamma": 0.99,
           "ent_coef": "auto", "net_arch": [64, 64], "comfort_per_wh": 1.0,
           "tracking_per_m2s2": 5.0}
    cfg.update(CONFIGS[args.config])
    if args.steps is not None:
        cfg["steps"] = args.steps

    params = params_from_json(args.params)
    train = [load_cycle(c) for c in CONTROL_SPLIT["train"]]
    weights = replace(RewardWeights(), comfort_per_wh=cfg["comfort_per_wh"],
                      tracking_per_m2s2=cfg["tracking_per_m2s2"])
    env = EnergyManagementEnv(params, train, weights=weights,
                              episode_steps=args.episode_steps,
                              use_forecast=False, seed=args.seed)
    model = SAC("MlpPolicy", env, seed=args.seed, verbose=0,
                learning_starts=1000, learning_rate=cfg["learning_rate"],
                gamma=cfg["gamma"], ent_coef=cfg["ent_coef"],
                policy_kwargs=dict(net_arch=cfg["net_arch"]))
    t0 = time.time()
    model.learn(total_timesteps=cfg["steps"], progress_bar=False)
    wall = time.time() - t0

    actor = from_sb3(model)
    actor_dir = Path(args.actor_dir)
    actor_dir.mkdir(parents=True, exist_ok=True)
    actor_path = actor_dir / f"sac-{args.config}-seed{args.seed}.npz"
    actor.save(actor_path)

    rules = RuleParams()
    kw = dict(soc0=args.soc0, t_ambient_c=args.t_ambient)
    evals = {}
    for name in EVAL_CYCLES:
        cyc = load_cycle(name)
        r_rule = simulate(params, cyc,
                          lambda o: rule_action(rules, soc_frac=o.soc_frac,
                                                v_mps=o.v_mps), **kw)
        r_act = simulate(params, cyc,
                         actor_policy(actor, cyc, params, use_forecast=False),
                         **kw)
        evals[name] = {
            "rule_eq_wh_per_km": r_rule.equivalent_wh_per_km,
            "actor_eq_wh_per_km": r_act.equivalent_wh_per_km,
            # Wh/km on the comparable scale, as in the paper: a policy that
            # falls behind the trace drives less distance, so total Wh would
            # flatter it.
            "gap_pct": 100.0 * (r_act.equivalent_wh_per_km
                                / r_rule.equivalent_wh_per_km - 1.0),
            "actor_tracking_rmse_mps": r_act.tracking_rmse_mps,
            "rule_tracking_rmse_mps": r_rule.tracking_rmse_mps,
            "actor_aux_shed_wh": r_act.aux_shed_wh,
        }
    out = {
        "config": args.config, "seed": args.seed, "settings": cfg,
        "wall_s": wall, "actor": str(actor_path), "cost": actor.cost(),
        "split": dict(CONTROL_SPLIT), "evals": evals,
        "provenance": "host-simulated, corrected plant, no board involved",
    }
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{args.config}-seed{args.seed}.json"
    path.write_text(json.dumps(out, indent=1, default=float) + "\n")
    gaps = " ".join(f"{k}={v['gap_pct']:+.2f}%" for k, v in evals.items())
    print(f"{args.config} seed {args.seed}: {wall/60:.1f} min  {gaps}",
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
