"""Deliberate faults for the fault-injection study of the plant audit.

Each fault is a small, plausible coding error of the kind that reached the
week-10 plant (a limit applied to the bill and not to the motion). The study
in scripts/run_fault_injection.py installs one at a time and asks which
check, gate or test notices it. Nothing here is used by a controller or a
campaign; with no fault installed the production code runs unchanged.

Faults live in one of three places, as real ones would:
  * inside Plant.step, through FaultyPlant (a copy of the step with switches);
  * in a helper the plant and the validation gate share (motor efficiency,
    road load, battery update, braking split, torque clamp), swapped in every
    module that imported it;
  * in the evaluation harness (the comparable-energy account in sim).

`direction` says which way the fault moves a controller that exploits it:
"optimistic" lets a controller be billed less than the physics allows,
"pessimistic" bills it more, "neutral" moves neither on its own.
"""

from __future__ import annotations

import contextlib
import math
import sys
from dataclasses import dataclass, replace
from typing import Callable, Iterator

import numpy as np

from evpil.plant import battery as _battery
from evpil.plant import longitudinal as _long
from evpil.plant import motor as _motor
from evpil.plant import plant as _plant
from evpil.plant import regen as _regen
from evpil.plant.auxiliary import aux_power_w
from evpil.plant.battery import (
    BatteryState, current_for_power, emf_v, terminal_voltage_v,
)
from evpil.plant.plant import Plant, PlantOutput, PlantState, _torque_for_power


@dataclass(frozen=True)
class Fault:
    fid: str
    name: str
    where: str          # "plant step", "shared helper", "harness"
    direction: str      # "optimistic", "pessimistic", "neutral"
    description: str


FAULTS: tuple[Fault, ...] = (
    Fault("F01", "Ceiling bills only", "plant step", "optimistic",
          "A binding discharge-power ceiling lowers the bill but not the "
          "torque (the original week-10 fault, ceiling path only)."),
    Fault("F02", "Current limit bills only", "plant step", "optimistic",
          "A binding pack current limit lowers the bill but not the torque."),
    Fault("F03", "Ceiling moves only the motion", "plant step", "pessimistic",
          "A binding ceiling removes torque but the pack is billed the "
          "uncapped request (mirror image of F01)."),
    Fault("F04", "Auxiliary load served free", "plant step", "optimistic",
          "When a limit binds, traction receives all delivered power and the "
          "auxiliary load is not subtracted."),
    Fault("F05", "Regeneration power ceiling ignored", "shared helper",
          "optimistic",
          "The braking split ignores the 50 kW regeneration ceiling."),
    Fault("F06", "Regeneration into a full pack", "shared helper", "optimistic",
          "Charging is allowed at or above the SOC ceiling."),
    Fault("F07", "Generating efficiency inverted", "shared helper", "optimistic",
          "Generating divides by efficiency instead of multiplying, so more "
          "electrical power returns than mechanical braking power."),
    Fault("F08", "Motoring efficiency inverted", "shared helper", "optimistic",
          "Motoring multiplies by efficiency instead of dividing, so less "
          "electrical power is drawn than mechanical power delivered."),
    Fault("F09", "Billed at EMF instead of terminal voltage", "plant step",
          "pessimistic",
          "Battery power is billed at open-circuit EMF times current, not at "
          "the terminal voltage."),
    Fault("F10", "Regeneration blend ignored", "plant step", "optimistic",
          "The bill credits the full braking power whatever blend is "
          "commanded; friction braking is still computed."),
    Fault("F11", "Charging does not raise SOC", "shared helper", "pessimistic",
          "Coulomb counting drops negative (charging) current."),
    Fault("F12", "SOC integrated with a 10x time step", "shared helper",
          "pessimistic",
          "The battery update uses the outer-loop period instead of the "
          "inner-loop period for SOC."),
    Fault("F13", "Grade sign flipped", "shared helper", "neutral",
          "Uphill is treated as downhill in the road-load model."),
    Fault("F14", "Aerodynamic drag halved", "shared helper", "optimistic",
          "The 1/2 rho cd A v^2 term loses its factor 1/2 a second time."),
    Fault("F15", "Shed cabin heat not charged back", "harness", "optimistic",
          "The comparable energy scale stops charging the shed auxiliary "
          "load back, so shedding looks like saving."),
    Fault("F16", "Motor power limit not enforced", "shared helper", "neutral",
          "The torque clamp keeps the 250 Nm limit and drops the 125 kW "
          "constant-power envelope."),
    Fault("F17", "Rotating mass omitted", "plant step", "optimistic",
          "Acceleration divides by the vehicle mass alone, dropping the "
          "identified rotational mass factor of 0.1706."),
)
BY_ID = {f.fid: f for f in FAULTS}

# Faults that live inside Plant.step.
_STEP_FAULTS = {"F01", "F02", "F03", "F04", "F09", "F10", "F17"}


class FaultyPlant(Plant):
    """Plant.step with one switchable fault. With fault=None it must match
    Plant bit for bit; tests/plant/test_faults.py holds it to that."""

    fault: str | None = None

    def step(self, state: PlantState, *, torque_nm: float, regen_blend: float,
             p_limit_w: float, grade_rad: float, t_ambient_c: float,
             dt_s: float, p_aux_w: float | None = None) -> PlantOutput:
        f = self.fault
        p = self.p
        # Resolve helpers through their modules so a swapped helper applies.
        omega = (state.v_mps / p.wheel_radius_m) * p.gear_ratio
        torque = _plant.clamp_torque(p.motor, torque_nm, omega)
        p_elec_w = _plant.electrical_power_w(p.motor, torque, omega)

        if p_elec_w < 0.0:
            p_regen_w, p_friction_w = _plant.split_braking(
                p_elec_w, regen_blend, regen_params=p.regen,
                batt_params=p.battery, batt_state=state.battery,
                v_term_v=emf_v(p.battery, state.battery))
            p_machine_w = p_elec_w if f == "F10" else p_regen_w
        else:
            p_regen_w, p_friction_w = 0.0, 0.0
            p_machine_w = p_elec_w

        p_aux = aux_power_w(p.aux, t_ambient_c) if p_aux_w is None else p_aux_w
        p_request_w = p_machine_w + p_aux
        p_batt_w = min(p_request_w, p_limit_w)
        p_bill_target = p_request_w if f == "F03" else p_batt_w

        i_raw = current_for_power(p.battery, state.battery, p_bill_target)
        i_batt = _plant.clamp_current(p.battery, state.battery, i_raw)
        v_term = terminal_voltage_v(p.battery, state.battery, i_batt)
        if f == "F09":
            p_batt_actual = emf_v(p.battery, state.battery) * i_batt
        else:
            p_batt_actual = v_term * i_batt

        # Torque reduction: what the pack did not deliver, the motor did not get.
        if p_elec_w > 0.0:
            if f == "F01":       # only the current clamp reduces torque
                short = p_batt_actual < p_batt_w * (1.0 - 1e-9)
                avail = p_batt_actual - p_aux
            elif f == "F02":     # only the ceiling reduces torque
                short = p_batt_w < p_request_w * (1.0 - 1e-9)
                avail = p_batt_w - p_aux
            elif f == "F03":     # motion capped at the ceiling, bill uncapped
                delivered = min(p_batt_actual, p_limit_w)
                short = delivered < p_request_w * (1.0 - 1e-9)
                avail = delivered - p_aux
            else:
                short = p_batt_actual < p_request_w * (1.0 - 1e-9)
                avail = p_batt_actual if f == "F04" else p_batt_actual - p_aux
            if short:
                torque = _torque_for_power(p.motor, omega, max(0.0, avail),
                                           torque)

        if torque >= 0.0:
            f_wheel = torque * p.gear_ratio * p.drivetrain_eta / p.wheel_radius_m
        else:
            f_wheel = torque * p.gear_ratio / (p.drivetrain_eta * p.wheel_radius_m)

        load = _plant.road_load(
            v_mps=state.v_mps, a_mps2=0.0, grade_rad=grade_rad,
            mass_kg=p.mass_kg, c_rr=p.c_rr, cd=p.cd,
            frontal_area_m2=p.frontal_area_m2,
            rot_mass_factor=p.rot_mass_factor)
        f_resist = load.rolling_n + load.aero_n + load.grade_n
        m_eff = p.mass_kg * (1.0 if f == "F17" else 1.0 + p.rot_mass_factor)
        a_mps2 = (f_wheel - f_resist) / m_eff

        p_mech_w = torque * omega
        batt_next = _plant.battery_step(p.battery, state.battery, i_batt, dt_s)
        next_state = PlantState(
            v_mps=state.v_mps + a_mps2 * dt_s, battery=batt_next,
            distance_m=state.distance_m + abs(state.v_mps) * dt_s,
            energy_wh=state.energy_wh + max(0.0, p_batt_actual) * dt_s / 3600.0)
        return PlantOutput(
            state=next_state, a_mps2=a_mps2, i_batt_a=i_batt, v_batt_v=v_term,
            p_batt_w=p_batt_actual, p_mech_w=p_mech_w, p_regen_w=p_regen_w,
            p_friction_w=p_friction_w, p_aux_w=p_aux)


# ---------------------------------------------------------------- helpers
_ORIG = {
    "electrical_power_w": _motor.electrical_power_w,
    "clamp_torque": _motor.clamp_torque,
    "road_load": _long.road_load,
    "battery_step": _battery.battery_step,
    "clamp_current": _battery.clamp_current,
    "split_braking": _regen.split_braking,
}


def _electrical_f07(params, torque_nm, omega_radps):
    p_mech = torque_nm * omega_radps
    if p_mech == 0.0:
        return 0.0
    eta = _motor.efficiency(params, torque_nm, omega_radps)
    return p_mech / eta


def _electrical_f08(params, torque_nm, omega_radps):
    p_mech = torque_nm * omega_radps
    if p_mech == 0.0:
        return 0.0
    eta = _motor.efficiency(params, torque_nm, omega_radps)
    return p_mech * eta


def _split_f05(p_brake_w, blend, *, regen_params, batt_params, batt_state,
               v_term_v):
    return _ORIG["split_braking"](
        p_brake_w, blend, regen_params=replace(regen_params,
                                               power_limit_w=float("inf")),
        batt_params=replace(batt_params, i_charge_max_a=float("inf")),
        batt_state=batt_state, v_term_v=v_term_v)


def _split_f06(p_brake_w, blend, *, regen_params, batt_params, batt_state,
               v_term_v):
    return _ORIG["split_braking"](
        p_brake_w, blend, regen_params=regen_params,
        batt_params=replace(batt_params, soc_max=2.0),
        batt_state=batt_state, v_term_v=v_term_v)


def _clamp_current_f06(params, state, i_a):
    i = float(np.clip(i_a, -params.i_charge_max_a, params.i_discharge_max_a))
    if i > 0.0 and state.soc_frac <= params.soc_min:
        return 0.0
    return i


def _battery_step_f11(params, state, i_a, dt_s):
    nxt = _ORIG["battery_step"](params, state, i_a, dt_s)
    if i_a < 0.0:
        nxt = replace(nxt, soc_frac=state.soc_frac)
    return nxt


def _battery_step_f12(params, state, i_a, dt_s):
    nxt = _ORIG["battery_step"](params, state, i_a, dt_s)
    d_soc = i_a * 10.0 * dt_s / (3600.0 * params.capacity_ah)
    soc = float(np.clip(state.soc_frac - d_soc, params.soc_min, params.soc_max))
    return replace(nxt, soc_frac=soc)


def _road_load_f13(v_mps, a_mps2, grade_rad, **kw):
    return _ORIG["road_load"](v_mps, a_mps2, -grade_rad, **kw)


def _road_load_f14(v_mps, a_mps2, grade_rad, *, cd, **kw):
    return _ORIG["road_load"](v_mps, a_mps2, grade_rad, cd=0.5 * cd, **kw)


def _clamp_torque_f16(params, torque_nm, omega_radps):
    return _ORIG["clamp_torque"](replace(params, power_max_w=float("inf")),
                                 torque_nm, omega_radps)


_HELPER_FAULTS: dict[str, dict[str, Callable]] = {
    "F05": {"split_braking": _split_f05},
    "F06": {"split_braking": _split_f06, "clamp_current": _clamp_current_f06},
    "F07": {"electrical_power_w": _electrical_f07},
    "F08": {"electrical_power_w": _electrical_f08},
    "F11": {"battery_step": _battery_step_f11},
    "F12": {"battery_step": _battery_step_f12},
    "F13": {"road_load": _road_load_f13},
    "F14": {"road_load": _road_load_f14},
    "F16": {"clamp_torque": _clamp_torque_f16},
}


def _swap_everywhere(old, new) -> list[tuple[object, str, object]]:
    """Replace every module-level binding of `old` in evpil.* and scripts.*."""
    undo = []
    for name, mod in list(sys.modules.items()):
        if mod is None or not (name.startswith("evpil") or name.startswith("scripts")
                               or name.startswith("test")):
            continue
        for attr, val in list(vars(mod).items()):
            if val is old:
                setattr(mod, attr, new)
                undo.append((mod, attr, old))
    return undo


def _shed_free_simulate(orig):
    def simulate(*a, **kw):
        r = orig(*a, **kw)
        return replace(r, aux_shed_wh=0.0)
    simulate.__wrapped__ = orig
    return simulate


@contextlib.contextmanager
def installed(fid: str | None) -> Iterator[None]:
    """Install one fault for the duration of the block. None installs the
    FaultyPlant with no fault, which must behave as the production plant."""
    from evpil.control import sim as _sim

    undo: list[tuple[object, str, object]] = []
    cls = type(f"FaultyPlant_{fid or 'none'}", (FaultyPlant,),
               {"fault": fid if fid in _STEP_FAULTS else None})
    undo += _swap_everywhere(Plant, cls)
    for helper, new in _HELPER_FAULTS.get(fid, {}).items():
        undo += _swap_everywhere(_ORIG[helper], new)
    if fid == "F15":
        undo += _swap_everywhere(_sim.simulate, _shed_free_simulate(_sim.simulate))
    try:
        yield
    finally:
        for mod, attr, old in reversed(undo):
            setattr(mod, attr, old)


def resist_oracle(params, v_mps: float, grade_rad: float) -> float:
    """Road resistance written out here, not through road_load, for the
    dynamics check. Same physics, independent code."""
    s = 0.0 if v_mps == 0.0 else math.copysign(1.0, v_mps)
    return (params.c_rr * params.mass_kg * 9.81 * math.cos(grade_rad) * s
            + 0.5 * 1.2 * params.cd * params.frontal_area_m2 * v_mps * v_mps * s
            + params.mass_kg * 9.81 * math.sin(grade_rad))
