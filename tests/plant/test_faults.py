"""The fault-injection plant must be the production plant when no fault is
installed, and must restore every swapped helper on exit."""

import numpy as np

from evpil.control import sim
from evpil.control.cycles import load_cycle
from evpil.control.rule_ems import RuleParams, rule_action
from evpil.plant import faults as F
from evpil.plant import motor, plant
from scripts.identify_params import params_from_json


def _run():
    params = params_from_json("data/i3_params.json")
    rules = RuleParams()
    cyc = load_cycle("us06")
    cyc = type(cyc)(cyc.name, cyc.dt_s, cyc.v_ref_mps[:3000],
                    cyc.grade_rad[:3000])
    return sim.simulate(params, cyc, lambda o: rule_action(
        rules, soc_frac=o.soc_frac, v_mps=o.v_mps), keep_trace=True)


def test_no_fault_is_bit_identical():
    ref = _run()
    with F.installed(None):
        assert sim.Plant.__name__ == "FaultyPlant_none"
        got = _run()
    assert ref.summary() == got.summary()
    assert np.array_equal(ref.trace.p_batt_w, got.trace.p_batt_w)


def test_install_restores_everything():
    before = (sim.Plant, plant.electrical_power_w, motor.electrical_power_w,
              sim.simulate)
    for f in F.FAULTS:
        with F.installed(f.fid):
            pass
    assert (sim.Plant, plant.electrical_power_w, motor.electrical_power_w,
            sim.simulate) == before


def test_original_fault_reproduced():
    """F01 must reproduce the published symptom: a 5 kW ceiling bills far
    less on US06 and still drives nearly the full distance."""
    params = params_from_json("data/i3_params.json")
    from evpil.control.rule_ems import EmsAction
    with F.installed("F01"):
        r = sim.simulate(params, load_cycle("us06"),
                         sim.fixed_policy(EmsAction(1.0, 5e3, 0.0)))
    assert r.distance_km > 12.5
    assert r.equivalent_wh_per_km < 20.0
