"""Review (Devil's Advocate): could a better-tuned low-pass filter close the
gap to the Kalman estimator?

US06 under the rule-based manager, noise floor (sigma_v 0.02 m/s) and ten
times it, five seeds each. Arms: low-pass alpha in {0.05, 0.1, 0.2, 0.3, 0.5},
the two-state Kalman estimator with its shipped allowances (q 0.002 m/s,
q_d 0.02 m/s^2, adaptive r), and the Kalman estimator with the lower
proportional gain of rev_pid_variants (kp 40). Host-simulated.

    PYTHONPATH="src:." python3 scripts/rev_lowpass_sweep.py
"""
import json
import statistics as st
from dataclasses import replace
from pathlib import Path

from evpil.control.cycles import load_cycle
from evpil.control.rule_ems import RuleParams, rule_action
from evpil.control.sim import DEFAULT_GAINS, simulate
from evpil.control.speed_estimators import KalmanSpeed
from scripts.identify_params import params_from_json

params = params_from_json("data/i3_params.json")
rules = RuleParams()
cyc = load_cycle("us06")
pol = lambda o: rule_action(rules, soc_frac=o.soc_frac, v_mps=o.v_mps)
kal = lambda: KalmanSpeed(params, q_mps=0.002, r_mps=0.02, adaptive=True, q_d_mps2=0.02)
ARMS = {f"alpha{a}": (DEFAULT_GAINS, a, None) for a in (0.05, 0.1, 0.2, 0.3, 0.5)}
ARMS["kalman"] = (DEFAULT_GAINS, 1.0, kal)
ARMS["kalman_low_kp"] = (replace(DEFAULT_GAINS, kp_nm_per_mps=40.0), 1.0, kal)
rows, summ = [], {}
for arm, (g, alpha, mk) in ARMS.items():
    for scale in (1, 10):
        for seed in range(5):
            r = simulate(params, cyc, pol, gains=g, speed_noise_mps=0.02 * scale,
                         seed=seed, speed_filter_alpha=alpha,
                         speed_estimator=mk() if mk else None)
            rows.append(dict(arm=arm, scale=scale, seed=seed,
                             wh_km=r.equivalent_wh_per_km, rmse=r.tracking_rmse_mps))
    f = [x for x in rows if x["arm"] == arm and x["scale"] == 1]
    n = [x for x in rows if x["arm"] == arm and x["scale"] == 10]
    summ[arm] = dict(floor_wh_km=st.mean(x["wh_km"] for x in f),
                     x10_wh_km=st.mean(x["wh_km"] for x in n),
                     floor_rmse=st.mean(x["rmse"] for x in f),
                     x10_rmse=st.mean(x["rmse"] for x in n))
    summ[arm]["loss_wh_km"] = summ[arm]["x10_wh_km"] - summ[arm]["floor_wh_km"]
    print(arm, {k: round(v, 3) for k, v in summ[arm].items()}, flush=True)
Path("docs/2026-12-05-revision/lowpass-sweep.json").write_text(
    json.dumps(dict(rows=rows, summary=summ), indent=1) + "\n")
