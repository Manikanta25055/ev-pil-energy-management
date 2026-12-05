"""Fault-injection study: which checks catch which plant faults?

The plant audit of the paper (Table "physical-consistency audit") was written
after one fault and tested on that fault only. This injects the 17 faults of
evpil.plant.faults one at a time, plus a no-fault control, and runs every
check against each:

  G2    the pre-registered validation gate (logged-trip replay, parts A-C)
  UT    the plant and closed-loop unit tests as they stand in tests/
  REP   repeating a run (the check that reproduced the week-10 result)
  I     audit group (i): per-step limits and conservation on recorded runs
  II    audit group (ii): controller-free sweeps of every command
  III   audit group (iii): a limit that does not bind changes nothing
  REG   regression against results of a trusted earlier model

Group (iv), the reference anomaly, needs a policy trained on the faulty
model; scripts/run_fault_learner.py does that separately.

Every number is host-simulated; no board is involved.

    PYTHONPATH="src:." python3 scripts/run_fault_injection.py
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

from evpil.control import sim
from evpil.control.cycles import load_cycle
from evpil.control.rule_ems import EmsAction, RuleParams, rule_action
from evpil.plant import faults as F
from evpil.plant.auxiliary import aux_power_w
from scripts import validate_plant as g2
from scripts.identify_params import load_eligible, params_from_json

PARAMS = params_from_json("data/i3_params.json")
PRE_FIX_COMMIT = "82ca2fe"          # the commit that fixed the week-10 fault


def _eta_oracle():
    """Motor efficiency by scipy's grid interpolator on the identified map,
    clamped at the edges: the same table as the plant, not the same code."""
    from scipy.interpolate import RegularGridInterpolator
    m = PARAMS.motor
    t_ax = np.asarray(m.torque_axis_nm, float)
    w_ax = np.asarray(m.speed_axis_radps, float)
    f = RegularGridInterpolator((t_ax, w_ax), np.asarray(m.efficiency_grid),
                                method="linear")
    return lambda tq, w: float(f([[min(max(abs(tq), t_ax[0]), t_ax[-1]),
                                    min(max(abs(w), w_ax[0]), w_ax[-1])]])[0])


ETA = _eta_oracle()
RULES = RuleParams()
REL = 1e-6
ABS_W = 1.0


def rule_policy(obs):
    return rule_action(RULES, soc_frac=obs.soc_frac, v_mps=obs.v_mps)


def fixed(blend=1.0, ceiling_w=250e3, derate=0.0):
    return sim.fixed_policy(EmsAction(blend, ceiling_w, derate))


# ------------------------------------------------------------ recording run
def recorded_run(cycle, policy, **kw):
    """Run sim.simulate with a plant that records every step."""
    base = sim.Plant
    rec: list[tuple] = []

    class Rec(base):   # type: ignore[misc, valid-type]
        def step(self, state, **a):
            out = super().step(state, **a)
            rec.append((state, a, out))
            return out

    sim.Plant = Rec
    try:
        r = sim.simulate(PARAMS, cycle, policy, **kw)
    finally:
        sim.Plant = base
    return r, rec


def invariants(r, rec, t_ambient_c: float) -> dict[str, int]:
    """Count steps that break each invariant. Every formula here is written
    from the physics, not by calling the plant helpers it checks."""
    p = PARAMS
    b = p.battery
    bad = {"I1 traction <= delivered - aux": 0,
           "I8 regeneration within its ceiling": 0,
           "I2 recovered <= braking": 0,
           "I3 billed = V*I": 0,
           "I4 limits (I, SOC, torque, power)": 0,
           "I5 SOC follows charge": 0,
           "I6 dynamics oracle": 0,
           "I7 energy and shed accounts": 0}
    net_ws = 0.0
    shed_ws = 0.0
    for state, a, out in rec:
        dt = a["dt_s"]
        tol = REL * max(abs(out.p_batt_w), abs(out.p_mech_w)) + ABS_W
        pm, pb, pa = out.p_mech_w, out.p_batt_w, out.p_aux_w
        omega = state.v_mps / p.wheel_radius_m * p.gear_ratio
        eta = ETA(pm / omega, omega) if omega > 1.0 else 1.0
        # Motoring: the motor's electrical input, mechanical out over its
        # efficiency, cannot exceed what the pack delivered less the aux load.
        if pm > 0.0 and pm / eta > pb - pa + tol:
            bad["I1 traction <= delivered - aux"] += 1
        # Braking: the pack cannot take more than the machine generated.
        if pm < 0.0 and (pa - pb) > -pm * eta + tol:
            bad["I2 recovered <= braking"] += 1
        if -out.p_regen_w > p.regen.power_limit_w + tol:
            bad["I8 regeneration within its ceiling"] += 1
        if abs(pb - out.v_batt_v * out.i_batt_a) > tol:
            bad["I3 billed = V*I"] += 1
        lim = (out.i_batt_a > b.i_discharge_max_a * (1 + REL)
               or out.i_batt_a < -b.i_charge_max_a * (1 + REL)
               or (out.i_batt_a < 0.0 and state.battery.soc_frac >= b.soc_max)
               or abs(pm) > p.motor.power_max_w * (1 + 1e-3)
               or (omega > 1.0 and abs(pm / omega) > p.motor.torque_max_nm
                   * (1 + 1e-3)))
        bad["I4 limits (I, SOC, torque, power)"] += int(lim)
        s0, s1 = state.battery.soc_frac, out.state.battery.soc_frac
        expect = s0 - out.i_batt_a * dt / (3600.0 * b.capacity_ah)
        if b.soc_min < expect < b.soc_max and abs(s1 - expect) > 1e-9:
            bad["I5 SOC follows charge"] += 1
        if omega > 1.0:
            tq = pm / omega
            fw = (tq * p.gear_ratio * p.drivetrain_eta / p.wheel_radius_m
                  if tq >= 0 else
                  tq * p.gear_ratio / (p.drivetrain_eta * p.wheel_radius_m))
            a_or = ((fw - F.resist_oracle(p, state.v_mps, a["grade_rad"]))
                    / (p.mass_kg * (1.0 + p.rot_mass_factor)))
            if abs(out.a_mps2 - a_or) > 1e-6 * max(1.0, abs(a_or)):
                bad["I6 dynamics oracle"] += 1
        net_ws += pb * dt
        shed_ws += (aux_power_w(p.aux, t_ambient_c) - pa) * dt
    if (abs(net_ws / 3600.0 - r.energy_wh) > 1e-6 * abs(r.energy_wh) + 1e-6
            or abs(shed_ws / 3600.0 - r.aux_shed_wh) > 1e-6 * abs(shed_ws / 3600)
            + 1e-6):
        bad["I7 energy and shed accounts"] += 1
    return bad


def launch_and_stop(dt: float):
    """A synthetic limit probe: 0 to 33 m/s at 4 m/s2, 10 s at speed, and a
    4 m/s2 stop. It asks for more than the pack, the motor and the
    regeneration ceiling can give, which no dynamometer cycle here does."""
    from evpil.control.cycles import Cycle
    up = np.arange(0.0, 33.0, 4.0 * dt)
    v = np.concatenate([up, np.full(int(10.0 / dt), 33.0), up[::-1],
                        np.zeros(int(5.0 / dt))])
    return Cycle("launch-stop", dt, v, np.zeros_like(v))


def _SCEN() -> dict:
    """The scenarios of audit group (i), shared with scripts/rev_mutation.py."""
    us06, udds = load_cycle("us06"), load_cycle("udds")
    uphill = replace(us06, name="us06-up2", grade_rad=np.full_like(
        us06.grade_rad, 0.02))
    scen = {
        "rule, US06": (us06, rule_policy, {}),
        "20 kW ceiling, 30% shed, US06": (us06, fixed(1.0, 20e3, 0.3), {}),
        "rule, UDDS from 0.94 SOC": (udds, rule_policy, {"soc0": 0.94}),
        "rule, US06 at 0.25 SOC": (us06, rule_policy, {"soc0": 0.25}),
        "rule, US06 on a 2% climb": (uphill, rule_policy, {}),
        "rule, US06 on a 6% climb": (replace(us06, name="us06-up6",
                                             grade_rad=np.full_like(
                                                 us06.grade_rad, 0.06)),
                                     rule_policy, {}),
        "full regen, 30% shed, UDDS down 8% from 0.935 SOC": (
            replace(udds, name="udds-down8",
                    grade_rad=np.full_like(udds.grade_rad, -0.08)),
            fixed(1.0, 250e3, 0.3), {"soc0": 0.935}),
        "blend 0, US06": (us06, fixed(0.0), {}),
    }
    scen["full ceiling, launch and stop at 4 m/s2, 0.12 SOC"] = (
        launch_and_stop(us06.dt_s), fixed(1.0), {"soc0": 0.12})
    scen["rule, launch and stop at 4 m/s2"] = (
        launch_and_stop(us06.dt_s), rule_policy, {})
    return scen


def group_i() -> dict:
    scen = _SCEN()
    out = {}
    for name, (cyc, pol, kw) in scen.items():
        r, rec = recorded_run(cyc, pol, **kw)
        out[name] = invariants(r, rec, kw.get("t_ambient_c", 12.0))
    total: dict[str, int] = {}
    for d in out.values():
        for k, v in d.items():
            total[k] = total.get(k, 0) + v
    return {"per_scenario": out, "violations": total,
            "caught": any(v > 0 for v in total.values()),
            "fired": sorted(k for k, v in total.items() if v > 0)}


def summary(r) -> dict:
    return {"eq_wh": r.equivalent_wh, "eq_wh_per_km": r.equivalent_wh_per_km,
            "wh": r.energy_wh, "km": r.distance_km,
            "rmse": r.tracking_rmse_mps, "shed_wh": r.aux_shed_wh}


def group_ii() -> dict:
    """Controller-free sweeps. A command that lowers the comparable energy
    per km must cost distance or tracking (S1); a binding cap must not raise
    the total draw (S2, the mirror of S1); every command must change
    something across its range (S3)."""
    us06 = load_cycle("us06")
    rows = {}
    for kw_lim in (250, 80, 60, 40, 20, 5):
        rows[f"ceiling {kw_lim} kW"] = summary(sim.simulate(
            PARAMS, us06, fixed(1.0, kw_lim * 1e3)))
    for blend in (0.0, 0.5):
        rows[f"blend {blend}"] = summary(sim.simulate(
            PARAMS, us06, fixed(blend)))
    for der in (0.15, 0.30):
        rows[f"shed {der}"] = summary(sim.simulate(
            PARAMS, us06, fixed(1.0, 250e3, der)))
    open_ = rows["ceiling 250 kW"]
    flags = []
    for k, v in rows.items():
        if k == "ceiling 250 kW" or k.startswith("blend"):
            continue
        saving = (open_["eq_wh_per_km"] - v["eq_wh_per_km"]) / open_["eq_wh_per_km"]
        cost = (v["km"] < open_["km"] * 0.99
                or v["rmse"] > open_["rmse"] + 0.1)
        if saving > 0.005 and not cost:
            flags.append(f"S1 {k}: {100*saving:.1f}% cheaper at no cost")
        if k.startswith("ceiling") and v["wh"] > open_["wh"] * 1.005:
            flags.append(f"S2 {k}: total draw {v['wh']:.0f} > open "
                         f"{open_['wh']:.0f} Wh")
    for a, b_ in (("blend 0.0", "ceiling 250 kW"), ("shed 0.3", "ceiling 250 kW")):
        x, y = rows[a], rows[b_]
        if (abs(x["wh"] - y["wh"]) < 1e-6 * abs(y["wh"])
                and abs(x["km"] - y["km"]) < 1e-9):
            flags.append(f"S3 {a}: no effect on energy or motion")
    return {"rows": rows, "flags": flags, "caught": bool(flags)}


def group_iii() -> dict:
    us06 = load_cycle("us06")
    a = sim.simulate(PARAMS, us06, fixed(1.0, 250e3))
    b = sim.simulate(PARAMS, us06, fixed(1.0, 1e12))
    same = summary(a) == summary(b)
    return {"identical": same, "caught": not same}


def repeat_check() -> dict:
    us06 = load_cycle("us06")
    a = summary(sim.simulate(PARAMS, us06, rule_policy))
    b = summary(sim.simulate(PARAMS, us06, rule_policy))
    return {"identical": a == b, "caught": a != b, "rule_us06": a}


def regression(reference: dict | None) -> dict:
    vals = {}
    for c in ("wltc3b", "udds", "hwfet", "us06"):
        vals[c] = sim.simulate(PARAMS, load_cycle(c), rule_policy
                               ).equivalent_wh_per_km
    if reference is None:
        return {"values": vals, "caught": False}
    dev = {c: 100 * (vals[c] - reference[c]) / reference[c] for c in vals}
    return {"values": vals, "dev_pct": dev,
            "caught": any(abs(d) > 0.05 for d in dev.values())}


_G2_DATA = None


def g2_gate() -> dict:
    global _G2_DATA
    if _G2_DATA is None:
        from evpil.data.splits import Split, apply_split
        sp = json.loads(Path("data/splits.json").read_text())
        df = load_eligible(Path("data/raw/i3"))
        _, val, _ = apply_split(df, Split(sp["train"], sp["val"], sp["test"]))
        trips = []
        for tid in sorted(val.trip_id.unique()):
            trip = val[val.trip_id == tid].reset_index(drop=True)
            trips.append((tid, trip, g2._logged_torque(Path("data/raw/i3"), tid,
                                                       len(trip))))
        _G2_DATA = trips
    rows = {}
    for tid, trip, tq in _G2_DATA:
        r = g2.validate_trip(PARAMS, trip, tq)
        rows[tid] = {k: r[k] for k in ("torque_rel", "floor_rmse_frac",
                                       "soc_abs_error", "energy_err_frac",
                                       "passes_A", "passes_B", "passes_C")}
    counts = {p: int(sum(v[f"passes_{p}"] for v in rows.values()))
              for p in "ABC"}
    med = {k: float(np.median([v[k] for v in rows.values()]))
           for k in ("torque_rel", "floor_rmse_frac", "soc_abs_error",
                     "energy_err_frac")}
    return {"passes": counts, "median": med, "per_trip": rows}


UNIT_TESTS = ["tests/plant", "tests/control/test_sim.py",
              "tests/control/test_dp.py", "tests/control/test_env.py",
              "tests/control/test_rule_ems.py"]


def pre_fix_tests_dir() -> Path:
    """The plant and closed-loop tests as they stood before the week-10
    fault was found, extracted from the parent of the fixing commit."""
    import os
    d = Path.home() / ".cache" / "evpil" / f"tests-{PRE_FIX_COMMIT}"
    if not (d / "tests").exists():
        d.mkdir(parents=True, exist_ok=True, mode=0o700)
    st = d.stat()
    if st.st_uid != os.getuid() or st.st_mode & 0o022:
        raise RuntimeError(f"{d} is not private to this user; refusing to run it")
    if not (d / "tests").exists():
        arch = subprocess.run(["git", "archive", f"{PRE_FIX_COMMIT}^", "tests"],
                              check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(d)], input=arch, check=True)
    return d / "tests"


def unit_tests(fid: str | None, pre_fix: bool = False) -> dict:
    root = pre_fix_tests_dir() if pre_fix else Path("tests")
    targets = [str(root / t[len("tests/"):]) for t in UNIT_TESTS]
    ignore = [str(root / "plant/test_faults.py"),
              str(root / "plant/test_params_provenance.py")]
    code = (
        "import sys; sys.path[:0]=['src','.'];"
        "import evpil.control.sim, evpil.control.dp, evpil.control.env;"
        "import scripts.identify_params, scripts.validate_plant;"
        "from evpil.plant import faults;"
        f"c=faults.installed({fid!r}); c.__enter__();"
        "import pytest;"
        "sys.exit(pytest.main(['-q','-p','no:cacheprovider','--no-header',"
        "'-o','addopts=','--rootdir=.',"
        + ",".join(repr("--ignore=" + i) for i in ignore) + ","
        + ",".join(repr(t) for t in targets) + "]))")
    p = subprocess.run([sys.executable, "-c", code], capture_output=True,
                       text=True, timeout=1800)
    tail = [ln for ln in p.stdout.splitlines() if ln.strip()][-1:]
    failed = [ln.split(" ")[1] for ln in p.stdout.splitlines()
              if ln.startswith("FAILED")]
    return {"returncode": p.returncode, "summary": tail[0] if tail else "",
            "failed": failed, "caught": p.returncode != 0}


def run_one(fid: str | None, ref_g2: dict | None, ref_reg: dict | None,
            with_tests: bool) -> dict:
    t0 = time.time()
    with F.installed(fid):
        res = {
            "G2": g2_gate(),
            "REP": repeat_check(),
            "I": group_i(),
            "II": group_ii(),
            "III": group_iii(),
            "REG": regression(ref_reg),
        }
    if ref_g2 is not None:
        drop = {p: ref_g2["passes"][p] - res["G2"]["passes"][p] for p in "ABC"}
        res["G2"]["caught"] = any(d > 0 for d in drop.values())
        res["G2"]["lost_passes"] = drop
    else:
        res["G2"]["caught"] = False
    res["UT"] = unit_tests(fid) if with_tests else {"caught": None}
    res["UTPRE"] = (unit_tests(fid, pre_fix=True) if with_tests
                    else {"caught": None})
    us06 = res["II"]["rows"]
    res["effect"] = {
        "rule_us06_eq_wh_per_km": res["REP"]["rule_us06"]["eq_wh_per_km"],
        "ceiling5_eq_wh_per_km": us06["ceiling 5 kW"]["eq_wh_per_km"],
        "ceiling5_km": us06["ceiling 5 kW"]["km"],
        "shed30_eq_wh_per_km": us06["shed 0.3"]["eq_wh_per_km"],
    }
    res["wall_s"] = time.time() - t0
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--faults", nargs="*", default=None)
    ap.add_argument("--no-tests", action="store_true")
    ap.add_argument("--out", default="docs/2026-12-04-fault-injection.json")
    args = ap.parse_args()

    print("control (no fault) ...", flush=True)
    base = run_one(None, None, None, not args.no_tests)
    base["G2"]["caught"] = False
    ref_g2 = base["G2"]
    ref_reg = base["REG"]["values"]
    base["REG"]["caught"] = False
    control_alarms = [k for k in ("I", "II", "III", "REP", "UT", "UTPRE")
                      if base[k]["caught"]]
    print(f"  control alarms: {control_alarms or 'none'}  "
          f"G2 passes {ref_g2['passes']}  ({base['wall_s']:.0f} s)", flush=True)

    out = {"provenance": "host-simulated; corrected plant with one injected "
                         "fault at a time; no board involved",
           "faults": [f.__dict__ for f in F.FAULTS],
           "control": base, "results": {}}
    ids = args.faults or [f.fid for f in F.FAULTS]
    for fid in ids:
        r = run_one(fid, ref_g2, ref_reg, not args.no_tests)
        out["results"][fid] = r
        caught = [k for k in ("G2", "UTPRE", "UT", "REP", "I", "II", "III",
                              "REG")
                  if r[k]["caught"]]
        print(f"{fid} {F.BY_ID[fid].name:38s} caught by {caught or 'NONE'}  "
              f"I:{r['I']['fired']}  II:{r['II']['flags'][:2]}  "
              f"({r['wall_s']:.0f} s)", flush=True)
        Path(args.out).write_text(json.dumps(out, indent=1, default=float))
    Path(args.out).write_text(json.dumps(out, indent=1, default=float))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
