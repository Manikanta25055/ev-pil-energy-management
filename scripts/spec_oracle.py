"""Specification oracle for the vehicle model (audit group (v), round 5).

The audit's groups (i) to (iv) test whether the model's energy account is
consistent with its motion; they cannot see an error that keeps the account
consistent, such as a wrong road-load term or a wrong battery equation, and
gate G2 sees such errors only when they move a logged trip past its
tolerance. This check compares the plant code with the model as the paper
and the parameter file state it: each equation of Section III-A (force
balance, motor power, equivalent circuit, auxiliary load, regeneration split)
is written out again here from that statement, without calling the plant's
helpers, and the code must agree with it to 1e-9 relative on randomly drawn
inputs across the operating envelope and on the edges of every limit.

It is a back-to-back check, so it finds code that departs from the stated
equations, not errors in the equations themselves. It was written by the
same authors as the plant, after the mutation results were known.

    PYTHONPATH="src:." python3 scripts/spec_oracle.py      # unmutated model
"""
from __future__ import annotations

import math
import sys

import numpy as np

RTOL = 1e-9
N_DRAWS = 4000
RHO, G = 1.2, 9.81            # stated constants of the road-load model
R0_FLOOR = 0.1                # series resistance never below 10% of nominal


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= RTOL * max(1.0, abs(a), abs(b))


# ---------------------------------------------------------------- the model as stated
def s_aux(aux, t_amb):
    p = (aux.p_base_w + aux.k_heat_w_per_c * max(0.0, aux.t_setpoint_c - t_amb)
         + aux.k_cool_w_per_c * max(0.0, t_amb - aux.t_setpoint_c))
    return max(0.0, p)


def s_road(P, v, a, th):
    sgn = (v > 0) - (v < 0)
    rolling = P.c_rr * P.mass_kg * G * math.cos(th) * sgn
    aero = 0.5 * RHO * P.cd * P.frontal_area_m2 * v * v * sgn
    grade = P.mass_kg * G * math.sin(th)
    inertia = P.mass_kg * (1.0 + P.rot_mass_factor) * a
    return rolling, aero, grade, inertia, rolling + aero + grade + inertia


def s_eta(m, tq, w):
    """Bilinear interpolation on the identified map, held at its edges."""
    ta = np.asarray(m.torque_axis_nm, float)
    wa = np.asarray(m.speed_axis_radps, float)
    t = min(max(abs(tq), ta[0]), ta[-1])
    x = min(max(abs(w), wa[0]), wa[-1])
    col = np.array([np.interp(t, ta, m.efficiency_grid[:, j]) for j in range(len(wa))])
    return float(np.interp(x, wa, col))


def s_pe(m, tq, w):
    pm = tq * w
    if pm == 0.0:
        return 0.0
    e = s_eta(m, tq, w)
    return pm / e if pm > 0 else pm * e


def s_clamp_torque(m, tq, w):
    if abs(w) > m.speed_max_radps:      # speed limiter withholds driving torque only
        return min(0.0, tq) if w >= 0 else max(0.0, tq)
    lim = m.torque_max_nm if w == 0 else min(m.torque_max_nm, m.power_max_w / abs(w))
    return min(max(tq, -lim), lim)


def s_ocv(b, s):
    return float(np.interp(s, b.ocv_soc_points, b.ocv_volts))


def s_r0(b, t):
    return max(b.r0_ohm * (1.0 + b.r0_temp_coeff_per_c * (t - b.t_ref_c)),
               R0_FLOOR * b.r0_ohm)


def s_current(b, soc, vrc, t, p):
    """Lower root of R0 i^2 - E i + P = 0; past the peak, the matched-load current."""
    e = s_ocv(b, soc) - vrc
    r0 = s_r0(b, t)
    d = e * e - 4 * r0 * p
    return e / (2 * r0) if d <= 0 else (e - math.sqrt(d)) / (2 * r0)


def s_clamp_current(b, soc, i):
    i = min(max(i, -b.i_charge_max_a), b.i_discharge_max_a)
    if i > 0 and soc <= b.soc_min:
        return 0.0
    if i < 0 and soc >= b.soc_max:
        return 0.0
    return i


def s_batt_step(b, soc, vrc, i, dt):
    soc2 = min(max(soc - i * dt / (3600.0 * b.capacity_ah), b.soc_min), b.soc_max)
    vrc2 = vrc + dt * (i / b.c1_farad - vrc / (b.r1_ohm * b.c1_farad))
    return soc2, vrc2


def s_split(rp, b, p_brake, blend, soc, v_term):
    if p_brake >= 0:
        return 0.0, 0.0
    bb = min(max(blend, rp.blend_min), rp.blend_max)
    if soc >= b.soc_max:
        return 0.0, p_brake
    ceiling = min(rp.power_limit_w, b.i_charge_max_a * max(v_term, 0.0))
    pr = max(bb * p_brake, -ceiling)
    return pr, p_brake - pr


# ---------------------------------------------------------------- comparisons
def check(P, mods, n=N_DRAWS, seed=7):
    """Return a list of (function, input) disagreements; empty means pass."""
    aux_m, bat_m, mot_m, reg_m, lon_m, pl_m = mods
    b, m, rp = P.battery, P.motor, P.regen
    rng = np.random.default_rng(seed)
    bad = []

    def chk(name, got, want, inp):
        got = np.atleast_1d(np.asarray(got, float))
        want = np.atleast_1d(np.asarray(want, float))
        if got.shape != want.shape or not all(_close(x, y) for x, y in zip(got, want)):
            bad.append((name, inp))

    soc_edges = [b.soc_min, b.soc_max, 0.85, 0.94, 0.07, 0.2, b.soc_min - 1e-6,
                 b.soc_max + 1e-6]
    w_max = m.speed_max_radps
    for k in range(n):
        t_amb = float(rng.uniform(-25, 40)) if k % 7 else float(rng.choice([21.0, 20.0, 22.0]))
        chk("aux_power_w", aux_m.aux_power_w(P.aux, t_amb), s_aux(P.aux, t_amb), t_amb)

        v = float(rng.uniform(-5, 50)) if k % 11 else 0.0
        a = float(rng.uniform(-6, 6))
        th = float(rng.uniform(-0.08, 0.08))
        rl = lon_m.road_load(v, a, th, mass_kg=P.mass_kg, c_rr=P.c_rr, cd=P.cd,
                             frontal_area_m2=P.frontal_area_m2,
                             rot_mass_factor=P.rot_mass_factor)
        chk("road_load", tuple(rl), s_road(P, v, a, th), (v, a, th))

        tq = float(rng.uniform(-1.3, 1.3) * m.torque_max_nm) if k % 13 else 0.0
        w = float(rng.uniform(-0.1, 1.2) * w_max) if k % 17 else float(rng.choice([0.0, w_max]))
        chk("efficiency", mot_m.efficiency(m, tq, w), s_eta(m, tq, w), (tq, w))
        chk("electrical_power_w", mot_m.electrical_power_w(m, tq, w), s_pe(m, tq, w), (tq, w))
        chk("clamp_torque", mot_m.clamp_torque(m, tq, w), s_clamp_torque(m, tq, w), (tq, w))

        soc = float(rng.uniform(0.0, 1.0)) if k % 5 else float(rng.choice(soc_edges))
        vrc = float(rng.uniform(-8, 8))
        tb = float(rng.uniform(-20, 50))
        st = bat_m.BatteryState(soc_frac=soc, v_rc_v=vrc, t_batt_c=tb)
        i = float(rng.uniform(-1.3, 1.3) * max(b.i_charge_max_a, b.i_discharge_max_a))
        dt = float(rng.choice([0.01, 0.1, 1.0]))
        p = float(rng.uniform(-80e3, 300e3))
        chk("ocv_v", bat_m.ocv_v(b, soc), s_ocv(b, soc), soc)
        chk("r0_at", bat_m.r0_at(b, tb), s_r0(b, tb), tb)
        chk("terminal_voltage_v", bat_m.terminal_voltage_v(b, st, i),
            s_ocv(b, soc) - i * s_r0(b, tb) - vrc, (soc, vrc, tb, i))
        chk("emf_v", bat_m.emf_v(b, st), s_ocv(b, soc) - vrc, (soc, vrc))
        chk("current_for_power", bat_m.current_for_power(b, st, p),
            s_current(b, soc, vrc, tb, p), (soc, vrc, tb, p))
        chk("clamp_current", bat_m.clamp_current(b, st, i), s_clamp_current(b, soc, i), (soc, i))
        nb = bat_m.battery_step(b, st, i, dt)
        chk("battery_step", (nb.soc_frac, nb.v_rc_v, nb.t_batt_c),
            (*s_batt_step(b, soc, vrc, i, dt), tb), (soc, vrc, i, dt))

        pb = float(rng.uniform(-150e3, 20e3))
        bl = float(rng.uniform(-0.3, 1.3))
        vt = float(rng.uniform(-10, 420))
        chk("split_braking", reg_m.split_braking(pb, bl, regen_params=rp, batt_params=b,
                                                 batt_state=st, v_term_v=vt),
            s_split(rp, b, pb, bl, soc, vt), (pb, bl, soc, vt))

        _check_step(P, pl_m, bat_m, rng, k, chk)

    # reset: a stopped car, empty RC branch, nothing driven or drawn yet
    for soc0 in (0.25, 0.55, 0.8, 0.85):
        s0 = pl_m.Plant(P).reset(soc0, 12.0, 20.0)
        chk("reset", (s0.v_mps, s0.battery.soc_frac, s0.battery.v_rc_v, s0.battery.t_batt_c,
                      s0.distance_m, s0.energy_wh), (0.0, soc0, 0.0, 20.0, 0.0, 0.0), soc0)
    return bad


def _check_step(P, pl_m, bat_m, rng, k, chk):
    """One plant step against the stated composition of the equations above."""
    b, m = P.battery, P.motor
    v = float(rng.uniform(0, 48)) if k % 9 else float(rng.choice([0.0, 0.5, 45.0]))
    soc = float(rng.uniform(0.05, 0.97)) if k % 5 else float(
        rng.choice([b.soc_min, b.soc_max, 0.85, 0.2]))
    vrc = float(rng.uniform(-6, 6))
    tb = float(rng.uniform(-10, 40))
    tq_cmd = float(rng.uniform(-1.2, 1.2) * m.torque_max_nm)
    blend = float(rng.uniform(-0.2, 1.2))
    lim = float(rng.choice([1e9, rng.uniform(0, 140e3), 40e3]))
    th = float(rng.uniform(-0.06, 0.06))
    t_amb = float(rng.uniform(-15, 35))
    dt = float(rng.choice([0.01, 0.1]))
    p_aux_in = None if k % 3 else float(rng.uniform(0, 6000))
    st = pl_m.PlantState(v_mps=v, battery=bat_m.BatteryState(soc, vrc, tb),
                         distance_m=float(rng.uniform(0, 1e4)), energy_wh=float(rng.uniform(0, 3e3)))
    out = pl_m.Plant(P).step(st, torque_nm=tq_cmd, regen_blend=blend, p_limit_w=lim,
                             grade_rad=th, t_ambient_c=t_amb, dt_s=dt, p_aux_w=p_aux_in)

    w = v / P.wheel_radius_m * P.gear_ratio
    tq = s_clamp_torque(m, tq_cmd, w)
    pe = s_pe(m, tq, w)
    e = s_ocv(b, soc) - vrc
    if pe < 0:
        pr, pf = s_split(P.regen, b, pe, blend, soc, e)
        pm = pr
    else:
        pr, pf, pm = 0.0, 0.0, pe
    p_aux = s_aux(P.aux, t_amb) if p_aux_in is None else p_aux_in
    p_req = pm + p_aux
    i = s_clamp_current(b, soc, s_current(b, soc, vrc, tb, min(p_req, lim)))
    v_term = e - i * s_r0(b, tb)
    p_batt = v_term * i
    inp = (v, soc, vrc, tb, tq_cmd, blend, lim, th, t_amb, dt, p_aux_in)
    chk("step:battery", (out.i_batt_a, out.v_batt_v, out.p_batt_w), (i, v_term, p_batt), inp)
    chk("step:braking", (out.p_regen_w, out.p_friction_w, out.p_aux_w), (pr, pf, p_aux), inp)

    # Torque the motor actually made, recovered from the reported shaft power
    # or, at standstill, from the acceleration.
    roll, aero, grade, _, _ = s_road(P, v, 0.0, th)
    meff = P.mass_kg * (1.0 + P.rot_mass_factor)
    if w > 0:
        tq_out = out.p_mech_w / w
    else:
        f = out.a_mps2 * meff + roll + aero + grade
        tq_out = f * P.wheel_radius_m / P.gear_ratio * (
            1 / P.drivetrain_eta if f >= 0 else P.drivetrain_eta)
    short = pe > 0 and p_batt < p_req * (1 - 1e-9)
    if not short:
        chk("step:torque", tq_out, tq, inp)
    else:
        avail = max(0.0, p_batt - p_aux)
        ok = (-1e-9 <= tq_out <= tq * (1 + 1e-9) + 1e-9
              and s_pe(m, tq_out, w) <= avail * (1 + 1e-9) + 1e-6
              and (tq_out >= tq * (1 - 1e-9) or w <= 0 or avail <= 0
                   or s_pe(m, tq_out, w) >= avail * (1 - 1e-3)))
        chk("step:torque-shortfall", 1.0 if ok else 0.0, 1.0, inp)
    tq_eff = tq_out if short else tq
    f_wheel = tq_eff * P.gear_ratio / P.wheel_radius_m * (
        P.drivetrain_eta if tq_eff >= 0 else 1 / P.drivetrain_eta)
    a = (f_wheel - (roll + aero + grade)) / meff
    soc2, vrc2 = s_batt_step(b, soc, vrc, i, dt)
    chk("step:motion", (out.a_mps2, out.state.v_mps, out.state.distance_m, out.p_mech_w),
        (a, v + a * dt, st.distance_m + abs(v) * dt, tq_eff * w), inp)
    chk("step:state", (out.state.battery.soc_frac, out.state.battery.v_rc_v,
                       out.state.battery.t_batt_c, out.state.energy_wh),
        (soc2, vrc2, tb, st.energy_wh + max(0.0, p_batt) * dt / 3600.0), inp)


def load_modules():
    from evpil.plant import auxiliary, battery, longitudinal, motor, plant, regen
    return auxiliary, battery, motor, regen, longitudinal, plant


def main() -> int:
    from scripts.identify_params import params_from_json
    P = params_from_json("data/i3_params.json")
    bad = check(P, load_modules())
    names = sorted({n for n, _ in bad})
    print({"disagreements": len(bad), "functions": names})
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
