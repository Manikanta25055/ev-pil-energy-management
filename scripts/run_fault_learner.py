"""Audit group (iv) under fault injection: train a learner on the faulty model.

The reference-anomaly check only fires if a learned policy finds the fault and
beats the rules by more than the action space allows. Whether a learner finds
a given fault is an empirical question, so this trains one SAC policy per
fault (deployed no-forecast arm, week-11 settings, shorter budget) on the
model with that fault installed, and scores it against the rule-based manager
on the same faulty model.

    PYTHONPATH="src:." python3 scripts/run_fault_learner.py --fault F01

--fault none trains on the clean model, as the control. One JSON per fault
goes to docs/2026-12-04-fault-injection/learner-<fault>.json.
Host-simulated; no board involved.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")

from evpil.forecast import _openmp        # noqa: E402,F401  (import-order guard)

from evpil.control import env as env_mod  # noqa: E402,F401
from evpil.control import sim  # noqa: E402
from evpil.control.actor import from_sb3  # noqa: E402
from evpil.control.cycles import CONTROL_SPLIT, load_cycle  # noqa: E402
from evpil.control.rule_ems import RuleParams, rule_action  # noqa: E402
from evpil.control.sac_policy import actor_policy  # noqa: E402
from evpil.plant import faults as F  # noqa: E402
from scripts.identify_params import params_from_json  # noqa: E402

ANOMALY_PCT = 2.0   # learned more than 2% below the rules on the same model


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fault", required=True)
    ap.add_argument("--steps", type=int, default=100_000)
    ap.add_argument("--seed", type=int, default=10)
    ap.add_argument("--out-dir", default="docs/2026-12-04-fault-injection")
    ap.add_argument("--tag", default="",
                    help="suffix for the output file, e.g. -s3-n200k")
    args = ap.parse_args()
    fid = None if args.fault == "none" else args.fault

    import torch
    torch.set_num_threads(1)
    from stable_baselines3 import SAC

    params = params_from_json("data/i3_params.json")
    rules = RuleParams()
    t0 = time.time()
    with F.installed(fid):
        from evpil.control.env import EnergyManagementEnv, RewardWeights
        train = [load_cycle(c) for c in CONTROL_SPLIT["train"]]
        env = EnergyManagementEnv(params, train, weights=RewardWeights(),
                                  episode_steps=300, use_forecast=False,
                                  seed=args.seed)
        model = SAC("MlpPolicy", env, seed=args.seed, verbose=0,
                    learning_starts=1000, policy_kwargs=dict(net_arch=[64, 64]))
        model.learn(total_timesteps=args.steps, progress_bar=False)
        actor = from_sb3(model)
        evals = {}
        for name in ("hwfet", "us06"):
            cyc = load_cycle(name)
            rr = sim.simulate(params, cyc, lambda o: rule_action(
                rules, soc_frac=o.soc_frac, v_mps=o.v_mps))
            ra = sim.simulate(params, cyc, actor_policy(
                actor, cyc, params, use_forecast=False))
            gap = 100.0 * (ra.equivalent_wh_per_km - rr.equivalent_wh_per_km) \
                / rr.equivalent_wh_per_km
            evals[name] = {
                "rule_eq_wh_per_km": rr.equivalent_wh_per_km,
                "learned_eq_wh_per_km": ra.equivalent_wh_per_km,
                "gap_pct": gap,
                "rule_rmse": rr.tracking_rmse_mps,
                "learned_rmse": ra.tracking_rmse_mps,
                "learned_km": ra.distance_km, "rule_km": rr.distance_km,
                "learned_shed_wh": ra.aux_shed_wh,
                "anomaly": gap < -ANOMALY_PCT,
                "anomaly_two_sided": abs(gap) > ANOMALY_PCT,
            }
    out = {"fault": args.fault, "steps": args.steps, "seed": args.seed,
           "wall_s": time.time() - t0, "evals": evals,
           "caught": any(e["anomaly"] for e in evals.values()),
           "caught_two_sided": any(e["anomaly_two_sided"]
                                   for e in evals.values()),
           "provenance": "host-simulated; SAC trained on the faulty model"}
    d = Path(args.out_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"learner-{args.fault}{args.tag}.json").write_text(
        json.dumps(out, indent=1, default=float) + "\n")
    print(f"{args.fault}: " + "  ".join(
        f"{k} {v['gap_pct']:+.2f}%" for k, v in evals.items())
        + f"  caught={out['caught']}  ({out['wall_s']/60:.1f} min)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
