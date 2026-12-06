"""Review (R2 W4): is the 10x-noise loss a property of the speed-loop tuning?

The shipped speed loop already low-passes its derivative (tau_d 0.05 s). This
runs US06 under the rule-based manager at the noise floor (sigma_v 0.02 m/s)
and at ten times it (0.2 m/s), five noise seeds each, for:
  shipped      kp 120, ki 40, kd 2, tau_d 0.05 s
  no_d         derivative term removed (kd 0)
  slow_d       derivative filter tau_d 0.2 s
  low_kp       kp 40 (a third), derivative as shipped
  lowpass      shipped gains, reading low-passed (alpha 0.1, the paper's arm)
and reports comparable Wh/km, the loss against the arm's own floor, tracking
RMSE and drive/brake torque sign reversals per km. Host-simulated.

    PYTHONPATH="src:." python3 scripts/rev_pid_variants.py
"""
import json
import statistics as st
from dataclasses import replace
from pathlib import Path

import numpy as np

from evpil.control.cycles import load_cycle
from evpil.control.rule_ems import RuleParams, rule_action
from evpil.control.sim import DEFAULT_GAINS, simulate
from scripts.identify_params import params_from_json

params = params_from_json("data/i3_params.json")
rules = RuleParams()
cyc = load_cycle("us06")
pol = lambda o: rule_action(rules, soc_frac=o.soc_frac, v_mps=o.v_mps)
ARMS = {
    "shipped": (DEFAULT_GAINS, 1.0),
    "no_d": (replace(DEFAULT_GAINS, kd_nm_s_per_mps=0.0), 1.0),
    "slow_d": (replace(DEFAULT_GAINS, tau_d_s=0.2), 1.0),
    "low_kp": (replace(DEFAULT_GAINS, kp_nm_per_mps=40.0), 1.0),
    "lowpass": (DEFAULT_GAINS, 0.1),
}
out = {"sigma_floor_mps": 0.02, "rows": []}
for arm, (g, alpha) in ARMS.items():
    for scale in (1, 10):
        for seed in range(5):
            r = simulate(params, cyc, pol, gains=g, speed_noise_mps=0.02 * scale,
                         seed=seed, speed_filter_alpha=alpha, keep_trace=True)
            tq = r.trace.torque_nm
            s = np.sign(tq[np.abs(tq) > 1.0])
            rev = int(np.sum(s[1:] != s[:-1]))
            out["rows"].append(dict(arm=arm, scale=scale, seed=seed,
                                    wh_km=r.equivalent_wh_per_km,
                                    rmse=r.tracking_rmse_mps,
                                    reversals_per_km=rev / r.distance_km))
summ = {}
for arm in ARMS:
    f = [x for x in out["rows"] if x["arm"] == arm and x["scale"] == 1]
    n = [x for x in out["rows"] if x["arm"] == arm and x["scale"] == 10]
    summ[arm] = dict(
        floor_wh_km=st.mean(x["wh_km"] for x in f),
        x10_wh_km=st.mean(x["wh_km"] for x in n),
        loss_wh_km=st.mean(x["wh_km"] for x in n) - st.mean(x["wh_km"] for x in f),
        floor_rmse=st.mean(x["rmse"] for x in f), x10_rmse=st.mean(x["rmse"] for x in n),
        x10_reversals_per_km=st.mean(x["reversals_per_km"] for x in n),
        floor_reversals_per_km=st.mean(x["reversals_per_km"] for x in f))
    print(arm, {k: round(v, 3) for k, v in summ[arm].items()}, flush=True)
out["summary"] = summ
Path("docs/2026-12-05-revision/pid-variants.json").write_text(json.dumps(out, indent=1) + "\n")
