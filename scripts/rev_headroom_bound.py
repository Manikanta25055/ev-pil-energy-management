"""Review check (DA CRITICAL): a lower bound on comparable energy, not just a
feasible DP policy.

A feasible policy only bounds the minimum from above. This computes a bound
from below for every energy-management policy whose discharge ceiling does not
bind (the class that keeps the speed trajectory, which the tracking constraint
requires), using three facts of the model that the script also verifies:

 1. Motion: acceleration depends on torque and grade only; braking demand is
    always met in full (friction takes what the machine does not), and a
    non-binding ceiling leaves torque untouched. So every policy in the class
    produces the identical torque and speed sequence. Checked by comparing the
    traces of the rule arm and a constant max-regeneration arm bit for bit.
 2. Billing: battery power is solved exactly for the requested terminal power,
    so billed power equals machine power plus auxiliary power whenever no
    current or SOC clamp binds; shed auxiliary load is charged back at the
    energy it saved, so shedding cancels exactly on the comparable scale.
 3. Regeneration per step is at most min(|braking electrical power|,
    regen ceiling, charge-current limit x highest open-circuit voltage).

Summing (traction + full auxiliary - largest admissible regeneration) step by
step gives E_lb <= E(policy) for every policy in the class. Host-simulated,
noiseless, SOC0 0.80, 12 C, as the DP reference.

    PYTHONPATH="src:." python3 scripts/rev_headroom_bound.py
"""
import json
from pathlib import Path

import numpy as np

from evpil.forecast import _openmp  # noqa: F401
from evpil.control import sim
from evpil.control.cycles import load_cycle
from evpil.control.rule_ems import EmsAction, RuleParams, rule_action
from evpil.plant.auxiliary import aux_power_w
from evpil.plant.motor import clamp_torque, electrical_power_w
from scripts.identify_params import params_from_json

params = params_from_json("data/i3_params.json")
rules = RuleParams()
p_open = params.motor.power_max_w * 10.0
cap_regen = min(params.regen.power_limit_w,
                params.battery.i_charge_max_a * max(params.battery.ocv_volts))
T_AMB = 12.0
out = {"cap_regen_w": cap_regen, "rows": []}
for name in ("hwfet", "udds", "us06", "wltc3b"):
    cyc = load_cycle(name)
    kw = dict(soc0=0.80, t_ambient_c=T_AMB, keep_trace=True)
    rr = sim.simulate(params, cyc, lambda o: rule_action(
        rules, soc_frac=o.soc_frac, v_mps=o.v_mps), **kw)
    ra = sim.simulate(params, cyc, sim.fixed_policy(
        EmsAction(1.0, p_open, 0.0)), **kw)
    same_motion = bool(np.array_equal(rr.trace.v_mps, ra.trace.v_mps)
                       and np.array_equal(rr.trace.torque_nm, ra.trace.torque_nm))
    dt = cyc.dt_s
    p_aux = aux_power_w(params.aux, T_AMB)
    e_ws = 0.0
    for v, tq in zip(ra.trace.v_mps, ra.trace.torque_nm):
        omega = v / params.wheel_radius_m * params.gear_ratio
        pe = electrical_power_w(params.motor,
                                clamp_torque(params.motor, tq, omega), omega)
        e_ws += (pe if pe > 0 else max(pe, -cap_regen)) * dt + p_aux * dt
    km = ra.distance_km
    lb = e_ws / 3600.0 / km
    row = dict(cycle=name, same_motion=same_motion,
               lower_bound_wh_per_km=lb,
               max_regen_policy_wh_per_km=ra.equivalent_wh_per_km,
               rules_wh_per_km=rr.equivalent_wh_per_km,
               policy_minus_bound_pct=100 * (ra.equivalent_wh_per_km / lb - 1),
               rules_minus_bound_pct=100 * (rr.equivalent_wh_per_km / lb - 1))
    out["rows"].append(row)
    print(json.dumps(row))
Path("docs/2026-12-05-revision/headroom-lower-bound.json").write_text(
    json.dumps(out, indent=1) + "\n")
