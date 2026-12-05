"""Review check (DA, group iv): does the original exploit reproduce on F01?

The policy deployed in the earlier campaign was trained on the faulty plant.
F01 re-installs that fault (ceiling path) in the corrected plant. Scoring the
original actor on F01 against the rules tells whether F01 is the same lever the
original policy found. Host-simulated.

    PYTHONPATH="src:." python3 scripts/rev_f01_original_actor.py
"""
import json
from pathlib import Path

from evpil.forecast import _openmp  # noqa: F401
from evpil.control import sim
from evpil.control.actor import Actor
from evpil.control.cycles import load_cycle
from evpil.control.rule_ems import RuleParams, rule_action
from evpil.control.sac_policy import actor_policy
from evpil.plant import faults as F
from scripts.identify_params import params_from_json

params = params_from_json("data/i3_params.json")
rules = RuleParams()
actor = Actor.load("data/actors/sac-without-forecast-seed3.npz")
out = {}
for fid in (None, "F01"):
    with F.installed(fid):
        for name in ("udds", "hwfet", "us06", "wltc3b"):
            cyc = load_cycle(name)
            rr = sim.simulate(params, cyc, lambda o: rule_action(
                rules, soc_frac=o.soc_frac, v_mps=o.v_mps))
            ra = sim.simulate(params, cyc, actor_policy(actor, cyc, params,
                                                        use_forecast=False))
            gap = 100 * (ra.equivalent_wh_per_km / rr.equivalent_wh_per_km - 1)
            out[f"{fid or 'clean'}/{name}"] = dict(
                rule=rr.equivalent_wh_per_km, learned=ra.equivalent_wh_per_km,
                gap_pct=gap, learned_rmse=ra.tracking_rmse_mps,
                learned_km=ra.distance_km)
            print(fid, name, f"{rr.equivalent_wh_per_km:.2f} {ra.equivalent_wh_per_km:.2f} {gap:+.2f}%  rmse {ra.tracking_rmse_mps:.3f}", flush=True)
Path("docs/2026-12-05-revision/f01-original-actor.json").write_text(
    json.dumps(out, indent=1) + "\n")
