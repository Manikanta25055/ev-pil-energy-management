"""Review round 4 (items 5 and 6): the lower bound per condition, and the
ranking on SOC-based energy.

(5) The lower bound of Section III-E was computed at SOC 0.80, without noise,
    on four cycles. Here it is computed on the host for each of the 12
    distinct conditions of the PIL comparison, built exactly as the campaign
    builds them (scripts/run_pil_campaign.scaled_cycle and
    evpil.control.scenarios), with speed-sensor noise at the condition's
    scale for each of the three draws (seed offsets 0, 100, 200; level i uses
    seed offset + i, as on the target). Host-simulated stand-in: the PIL
    noise also touches the other measured channels, which the host sim does
    not perturb. For each condition and draw it records
      - the rules (Python mirror of the firmware rules) on the comparable scale,
      - the constant maximum-recovery policy (blend 1, no shedding, open
        ceiling) on the same scale,
      - E_lb along the common trajectory (Eq. 7, regeneration clipped at
        50 kW),
      - whether the rules and the max-recovery policy produce bit-identical
        speed and torque traces (Property 1), and where the gaps come from:
        the rules' regeneration taper above SOC 0.85, the regeneration fade
        below 2 m/s, the charge-current limit and the upper SOC limit.

(6) Terminal billing does not count the pack's internal (R0, RC) loss. A
    ranking on SOC-based energy, the energy drawn at the open-circuit
    voltage, is computed from every analysed PIL run's start and end SOC:
        E_soc = C_b * integral_{soc_end}^{soc_start} V_oc(s) ds   (Wh)
    which equals the integral of V_oc * i dt under Coulomb counting. Shed
    heat is charged back as on the comparable scale. The identity is checked
    on host runs against the step-by-step integral of V_oc * i.

    PYTHONPATH="src:." python3 scripts/rev_bound_per_condition.py
"""
import json
import statistics as st
from pathlib import Path

import numpy as np

from evpil.forecast import _openmp  # noqa: F401
from evpil.control import sim
from evpil.control.cycles import Cycle
from evpil.control.rule_ems import EmsAction, RuleParams, rule_action
from evpil.control.scenarios import AXES, NOISE_SIGMA
from evpil.plant.auxiliary import aux_power_w
from evpil.plant.battery import ocv_v
from evpil.plant.motor import clamp_torque, electrical_power_w
from scripts.identify_params import params_from_json
from scripts.rev_reanalysis import CELLS, runs, wilcoxon
from scripts.run_pil_campaign import CTRL_PERIOD_S, T_AMBIENT_C, T_BATT_C, scaled_cycle

P = params_from_json("data/i3_params.json")
RULES = RuleParams()
P_OPEN = P.motor.power_max_w * 10.0
CAP = min(P.regen.power_limit_w, P.battery.i_charge_max_a * max(P.battery.ocv_volts))
OUT = Path("docs/2026-12-06-revision")


def level(axis, name):
    return next(l for l in AXES[axis] if l.level == name)


def level_index(axis, name):
    return [l.level for l in AXES[axis]].index(name)


def e_soc_wh(soc_start, soc_end, n=4001):
    s = np.linspace(soc_end, soc_start, n)
    v = np.array([ocv_v(P.battery, x) for x in s])
    return P.battery.capacity_ah * np.trapezoid(v, s)


def host_condition(axis, name, offset):
    sc = level(axis, name)
    v, _, g = scaled_cycle(sc.cycle, aggression=sc.aggression,
                           grade_offset_rad=sc.grade_offset_rad, dt_s=CTRL_PERIOD_S)
    cyc = Cycle(name=f"{axis}/{name}", dt_s=CTRL_PERIOD_S, v_ref_mps=v, grade_rad=g)
    seed = offset + level_index(axis, name)
    kw = dict(soc0=sc.soc0, t_ambient_c=T_AMBIENT_C, t_batt_c=T_BATT_C,
              keep_trace=True, seed=seed,
              speed_noise_mps=NOISE_SIGMA["v_mps"] * sc.noise_scale)
    rr = sim.simulate(P, cyc, lambda o: rule_action(
        RULES, soc_frac=o.soc_frac, v_mps=o.v_mps), **kw)
    ra = sim.simulate(P, cyc, sim.fixed_policy(EmsAction(1.0, P_OPEN, 0.0)), **kw)
    same = bool(np.array_equal(rr.trace.v_mps, ra.trace.v_mps)
                and np.array_equal(rr.trace.torque_nm, ra.trace.torque_nm))
    p_aux = aux_power_w(P.aux, T_AMBIENT_C)
    e_ws, brake_ws, over_cap_ws = 0.0, 0.0, 0.0
    for vv, tq in zip(ra.trace.v_mps, ra.trace.torque_nm):
        om = vv / P.wheel_radius_m * P.gear_ratio
        pe = electrical_power_w(P.motor, clamp_torque(P.motor, tq, om), om)
        e_ws += (pe if pe > 0 else max(pe, -CAP)) * CTRL_PERIOD_S + p_aux * CTRL_PERIOD_S
    lb = e_ws / 3600.0 / ra.distance_km
    tr = ra.trace
    # Where the max-recovery policy fell short of the bound: charge-current
    # clamp (|i| at the limit while braking) or the upper SOC limit.
    i_lim = np.sum((tr.i_batt_a <= -P.battery.i_charge_max_a + 1e-9))
    soc_hi = np.sum(tr.soc_frac >= P.battery.soc_max - 1e-12)
    # Steps outside the bound's class, where the pack did not deliver the
    # full request: the max-recovery run at the discharge-current limit, and
    # the rules' own power ceiling binding (125 kW, 40 kW below SOC 0.20).
    i_dis = np.sum(tr.i_batt_a >= P.battery.i_discharge_max_a - 1e-6)
    rt = rr.trace
    rules_ceiling = np.sum(rt.p_batt_w >= rt.p_limit_w - 1e-3)
    # Host check of the SOC-based identity on this run.
    ocv_i = sum(ocv_v(P.battery, s) * i for s, i in zip(tr.soc_frac, tr.i_batt_a)) * CTRL_PERIOD_S / 3600
    soc_end = ra.soc_end
    ident = e_soc_wh(sc.soc0, soc_end)
    return dict(
        condition=f"{axis}/{name}", seed=seed, cycle=sc.cycle, soc0=sc.soc0,
        grade=sc.grade_offset_rad, noise=sc.noise_scale, aggression=sc.aggression,
        same_motion=same, rules=rr.equivalent_wh_per_km,
        max_recovery=ra.equivalent_wh_per_km, lower_bound=lb,
        rules_minus_bound_pct=100 * (rr.equivalent_wh_per_km / lb - 1),
        maxrec_minus_bound_pct=100 * (ra.equivalent_wh_per_km / lb - 1),
        rules_minus_maxrec_pct=100 * (rr.equivalent_wh_per_km / ra.equivalent_wh_per_km - 1),
        maxrec_steps_at_charge_limit=int(i_lim), maxrec_steps_at_soc_max=int(soc_hi),
        maxrec_steps_at_discharge_limit=int(i_dis), rules_steps_at_ceiling=int(rules_ceiling),
        steps=int(len(tr.v_mps)),
        rules_soc_max=float(np.max(rr.trace.soc_frac)), maxrec_soc_max=float(np.max(tr.soc_frac)),
        rules_tracking_rmse=rr.tracking_rmse_mps,
        soc_identity_rel_err=abs(ident - ocv_i) / abs(ocv_i) if ocv_i else 0.0)


def soc_ranking():
    """Learned minus rules per condition on terminal and SOC-based scales,
    over the three analysed draws (same run sets as rev_reanalysis 'analysed')."""
    orig = json.loads(Path("docs/week11-pil-corrected.json").read_text())["runs"]
    sets = {0: ({(r["scenario"], r["level"]): r for r in orig if r["controller"] == "rule"},
                {(r["scenario"], r["level"]): r for r in orig if r["controller"] == "actor"})}
    for off in (100, 200):
        sets[off] = (runs(f"docs/2026-10-14-pil-repeats-rule-s{off}.json"),
                     runs(f"docs/2026-10-14-pil-repeats-actor-s{off}.json"))

    def soc_scale(r):
        return (e_soc_wh(r["soc_start"], r["soc_end"]) + r["aux_shed_wh"]) / r["distance_km"]

    rows = []
    for c in CELLS:
        term = [100 * (sets[o][1][c]["equivalent_wh_per_km"] /
                       sets[o][0][c]["equivalent_wh_per_km"] - 1) for o in sets]
        soc = [100 * (soc_scale(sets[o][1][c]) / soc_scale(sets[o][0][c]) - 1) for o in sets]
        loss_r = [soc_scale(sets[o][0][c]) - sets[o][0][c]["equivalent_wh_per_km"] for o in sets]
        loss_a = [soc_scale(sets[o][1][c]) - sets[o][1][c]["equivalent_wh_per_km"] for o in sets]
        rows.append(dict(condition="/".join(c), terminal_diffs=term, soc_diffs=soc,
                         terminal_mean=st.mean(term), soc_mean=st.mean(soc),
                         internal_loss_rules_wh_per_km=st.mean(loss_r),
                         internal_loss_learned_wh_per_km=st.mean(loss_a)))
    m = [r["soc_mean"] for r in rows]
    return dict(rows=rows, soc_median=st.median(m), soc_higher=sum(v > 0 for v in m),
                soc_runs_higher=sum(v > 0 for r in rows for v in r["soc_diffs"]),
                terminal_runs_higher=sum(v > 0 for r in rows for v in r["terminal_diffs"]),
                soc_wilcoxon=wilcoxon(m),
                terminal_median=st.median([r["terminal_mean"] for r in rows]))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [host_condition(*c, off) for c in CELLS for off in (0, 100, 200)]
    by = {}
    for r in rows:
        by.setdefault(r["condition"], []).append(r)
    summary = []
    for cond, rs in by.items():
        summary.append(dict(
            condition=cond,
            rules_minus_bound_pct=[round(r["rules_minus_bound_pct"], 4) for r in rs],
            maxrec_minus_bound_pct=[round(r["maxrec_minus_bound_pct"], 4) for r in rs],
            rules_minus_maxrec_pct=[round(r["rules_minus_maxrec_pct"], 4) for r in rs],
            same_motion=[r["same_motion"] for r in rs],
            maxrec_steps_at_charge_limit=[r["maxrec_steps_at_charge_limit"] for r in rs],
            maxrec_steps_at_soc_max=[r["maxrec_steps_at_soc_max"] for r in rs],
            maxrec_steps_at_discharge_limit=[r["maxrec_steps_at_discharge_limit"] for r in rs],
            rules_steps_at_ceiling=[r["rules_steps_at_ceiling"] for r in rs],
            steps=rs[0]["steps"],
            rules_soc_max=[round(r["rules_soc_max"], 4) for r in rs]))
        print(json.dumps(summary[-1]), flush=True)
    soc = soc_ranking()
    out = dict(provenance="host-simulated bound per condition (speed noise only); "
                          "SOC-based ranking computed from the analysed PIL records",
               cap_regen_w=CAP, per_run=rows, per_condition=summary, soc_ranking=soc,
               max_soc_identity_rel_err=max(r["soc_identity_rel_err"] for r in rows))
    (OUT / "bound-per-condition.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(json.dumps({k: soc[k] for k in ("soc_median", "soc_higher", "soc_runs_higher",
                                         "soc_wilcoxon", "terminal_median")}, default=float))
    for r in soc["rows"]:
        print(r["condition"], round(r["terminal_mean"], 3), round(r["soc_mean"], 3),
              round(r["internal_loss_rules_wh_per_km"], 3), round(r["internal_loss_learned_wh_per_km"], 3))
    print("identity err", out["max_soc_identity_rel_err"])


if __name__ == "__main__":
    main()
