# VEHICLE MODEL AND THE POWER-LIMIT ARTEFACT {#sec:plant}

Every controller in this study acts on a simulated vehicle, so a fault in that vehicle enters every comparison. One such fault produced an 8.28% mean energy saving for the learned policy that did not exist. This section describes the model, what its validation did not test, and the fault, its discovery and the checks it implies.

## Data

The model was identified and validated on a public archive of 70 trips of a BMW i3 [@i3data], logged every 0.1 s. Eligibility tests were fixed before any fit: state of charge (SOC) present, no charging, and two heater-power channels present and in agreement. Thirty-three trips passed, all in winter, so the validated envelope has a mean ambient temperature from -3.3 to 10.2 °C. The 33 were split by trip into 19 for identification, 7 for validation and 7 sealed for a final test. The test trips were opened once, on 2026-12-05, after every model choice in the paper had been made; their results are reported below and in Section @sec:forecast.

The Vehicle Energy Dataset (VED) [@ved] served for a transfer check. The campaigns use three dynamometer schedules [@epacycles]: UDDS (1369 s, 11.99 km), HWFET (765 s, 16.51 km) and US06 (600 s, 12.89 km).

## Longitudinal Model

The force balance (@eq:plant-force) sets the acceleration, with mass $m$, rotational mass factor $e$, speed $v$, wheel force $F_{t}$, rolling and drag coefficients $c_{rr}$ and $c_{d}$, frontal area $A$, air density $\rho$ and grade $\theta$.

$$ m(1+e)\dot{v} = F_{t} - m g c_{rr}\cos\theta - \tfrac{1}{2}\rho c_{d} A v^{2} - m g \sin\theta $$ {#eq:plant-force}

Torque $T$ becomes wheel force through the gear ratio, wheel radius and drivetrain efficiency. Electrical power uses motor speed $\omega$ and an efficiency $\eta$ from a map identified on training trips only.

$$ P_{e} = T\omega/\eta(T,\omega) \;\; (T\omega > 0), \qquad P_{e} = T\omega\,\eta(T,\omega) \;\; (T\omega < 0) $$ {#eq:plant-motor}

The battery is a first-order equivalent circuit with terminal voltage $V_{t}$, open-circuit voltage $V_{oc}$ at SOC $s$, current $i$, resistance $R_{0}$ and an $R_{1}C_{1}$ branch; its open-circuit curve, branch values and current limits are assumptions.

$$ V_{t} = V_{oc}(s) - i R_{0} - v_{1}, \qquad \dot{s} = -\frac{i}{3600\,C_{b}}, \qquad \dot{v}_{1} = \frac{i}{C_{1}} - \frac{v_{1}}{R_{1}C_{1}} $$ {#eq:plant-battery}

The auxiliary load is 543 W at rest (measured) plus 127.3 W per degree below a 21 °C setpoint (fitted); the cooling slope is unidentified, because every eligible trip is colder than the setpoint. Regenerative braking returns a fraction of the braking power, limited by an assumed 50 kW ceiling and the pack's charge current. Table @tab:plant-params lists the main parameters.

## Validation Against Logged Trips

Gate G2 was written before the fit and passes only if every validation trip meets its bounds. Its original single criterion failed all seven trips without saying which model was at fault, so it was split into three parts with both original thresholds kept. Part A: torque inverted from the speed profile within 50% of the logged-torque standard deviation, the only new number. Part B: battery power, driven by logged torque, within 10% of mean absolute power. Part C: terminal SOC within 2 percentage points (pp).

The gate fails on Part C. Parts A and B pass on 7 of 7 trips (worst case 48.6% and 8.3%), and Part C on 6 of 7, with a median of 0.19 pp. Trip B08 misses by 2.45 pp against 2.00 pp; the bound was kept. The 50% bound of Part A was committed with these torque results, so it is not blind.

The seven sealed test trips, scored with the same code and parameters, pass all three parts: worst cases 29.5% (Part A), 7.8% (Part B) and 1.19 pp (Part C), with a median SOC error of 0.66 pp and trip-energy errors of 2.2% to 7.3% of both signs (host-simulated). Part A's worst case on these trips sits well inside its bound, which is the first test of that bound on data it was not written beside.

G2 checks the model along logged trajectories: logged torque goes in, and battery power and SOC come out. The controllers here send the model a battery power ceiling, and a replay of logged torque never asks the model to enforce one. The path that carried the fault below lay outside everything G2 exercised, so the gate could not have failed on it.

## The Earlier Campaign and the Apparent Gain {#sec:artefact}

The first processor-in-the-loop (PIL) campaign ran both energy managers on the ESP32-S3 target [@esp32s3] against this model, over six factors at three levels each: 36 runs, 32 of them valid (Section @sec:ems). The Soft Actor-Critic (SAC) policy [@haarnoja2018] used less energy than the rule-based manager in 14 of 16 valid settings, by 8.28% on average and by up to 21.6% at driver aggression 1.5, on the comparable energy scale of Section @sec:platform (PIL-evaluated). Fig. @fig:plant-reversal shows each setting. In Fig. @fig:plant-reversal a negative value means the learned policy used less energy; each cell is one PIL-evaluated run, and five of the 16 settings repeat the nominal US06 condition.

![fig:plant-reversal](paper/figures/fig-plant-reversal.png){width=col}
Caption: Learned minus rule-based energy per setting, in the earlier campaign on the faulty model and in the corrected campaign.

The gain rose with demand on three axes: 7.57%, 14.54% and 21.61% across driver aggression 1.0, 1.25 and 1.5, and 4.79%, 7.53% and 10.14% across downhill, flat and uphill. On the two gentlest cycles it was absent, with the learned policy using 0.27% (UDDS) and 0.09% (HWFET) more. A repeat campaign the next day, on firmware that also logged the discharge ceiling, reproduced it at 14 of 16 settings and 8.29% (PIL-evaluated). The ceiling averaged 72.0 kW for the learned policy and 123.4 kW for the rules over the valid settings. A repeat shows that a result is reproducible on a model, not that the model bills fairly.

## The Mechanism

Each energy manager sends the model a ceiling $P_{lim}$ on battery discharge power. The model applied it to the bill and not to the motion.

$$ P_{b} = \min(P_{m} + P_{a},\, P_{lim}), \qquad a = f(T_{req}) $$ {#eq:plant-limit}

Here $P_{m}$ is the machine power, $P_{a}$ the auxiliary load and $T_{req}$ the torque requested before any cap. The battery was charged $P_{b}$ while acceleration came from $T_{req}$, so billed and delivered power parted wherever demand exceeded the ceiling. A controller that lowered the ceiling was charged less and still received the motion it asked for.

The cause was isolated with no controller in the loop. A constant ceiling was held over US06 on the model before the fix, read from the repository history (Fig. @fig:plant-correction, host-simulated). A 5 kW ceiling drove all 12.888 km at 8.05 Wh/km, with the same 0.0013 m/s tracking error as an open ceiling at 190.39 Wh/km. A constant 40 kW ceiling billed 174.85 Wh/km. The deployed learned policy, simulated on that model, scored 176.71 Wh/km against 176.53 measured on the target. Before the fix a lower ceiling cut the billed energy and left the distance unchanged; after it, the ceiling also cuts the distance (host-simulated, no controller in the loop).

![fig:plant-correction](paper/figures/fig-plant-correction.png){width=col}
Caption: Billed energy and distance driven under a constant battery power ceiling on US06, before and after the fix.

## How It Was Found

The gates did not find it. G2 never exercised the ceiling path. The campaign tables carried three cues. The learned policy finished 7% below the dynamic-programming (DP) reference of 190.39 Wh/km at equal tracking, a feasible policy the rules matched within 0.04%; its advantage grew with demand; and it vanished on UDDS and HWFET, where demand stays under the 40 kW floor of the ceiling range. The fault was found 15 days after the first campaign.

Two explanations recorded on the way, peak-current shaving and power limiting by the learned policy alone, were both wrong. The controller-free sweep settled it.

## The Fix and Its Consequences

The fix gives the motor the power the pack delivered less the auxiliary load, reduces torque to match, and computes acceleration from the reduced torque. Serving the auxiliary load before traction when a limit binds is a modelling choice, not a property of the i3; a vehicle that sheds cabin load first would give traction slightly more power at a binding limit. The choice matters only when the ceiling binds, which the rules and the DP reference never make it do. Four unit tests and one cycle-level test were added. Two limits that never bind give bit-identical outputs, and a starving ceiling must cost distance and tracking, not only the bill.

On the corrected model a 5 kW ceiling gives 156.16 Wh/km over 4.453 km with 16.15 m/s tracking error, and a 40 kW ceiling gives 189.80 Wh/km against 174.85 before (host-simulated). The rule-based manager and the DP reference did not change, since their ceiling never bound. The learned policy on US06 moved from 176.71 to 190.71 Wh/km, against 190.47 for the rules, with tracking error 0.48 m/s against 0.0013 m/s. On the target, across 16 valid settings, the corrected rule arm differed from the repeat campaign by +0.07% on average (95% interval -0.03 to +0.17%), 0.46% at worst, against 0.57% at worst between two campaigns that differed only in the day (PIL-evaluated). The corrected comparison is in Section @sec:ems.

## The Audit the Case Implies {#sec:checks}

Fixing one billing rule is a repair. The reusable part is the audit, which asks whether every command a controller sends acts on the model's physics as well as on its energy account. Table @tab:plant-checks sets it out in four groups, with the actuator path each check exercised, what it showed and what it leaves untested. All of these checks were written after the fault, and none was a gate fixed in advance. In Table @tab:plant-checks, faulty means the pre-fix model loaded from the version history, and every entry is host-simulated.

Table: tab:plant-checks | The physical-consistency audit: purpose, path exercised, result and coverage of each check. | width=page
| Group | Check | Purpose | Path exercised | Observed | Coverage |
|---|---|---|---|---|---|
| (i) Limits and conservation | Traction never exceeds what the battery supplied; a binding limit removes torque | Billed and delivered power must agree | Discharge-power ceiling; pack current limit | Faulty fails; corrected passes four unit tests and one cycle test | Tested |
| (i) Limits and conservation | Regeneration boundary against an oracle that does not call the plant helpers | Braking split, charge-current and SOC limits, terminal-port energy | Regeneration and charging | Seven cases pass on the corrected model | Tested, corrected model only |
| (ii) Controller-free sweep | Constant ceiling held over US06; energy and distance must fall together | A saving must carry a physical cost | Discharge-power ceiling, 5 to 250 kW | Faulty: 8.05 Wh/km at 5 kW, distance unchanged. Corrected: 156.16 Wh/km over 4.453 km | Tested |
| (ii) Controller-free sweep | Same sweep for the regeneration blend and the heater derate | As above | Blend 0 to 1; shed 0 to 0.3 | Silent on the corrected model; flags the planted blend and shed faults (Section @sec:fault-injection) | Tested under fault injection |
| (iii) Non-binding invariance | A limit that does not bind leaves every output unchanged | A fix must not move unaffected arms | 250 kW against open ceiling; rule arm; DP reference | Bit-identical; rule arm +0.07% on the target; all 28 stored results reproduced | Tested |
| (iv) Reference anomaly | A learned result well past a feasible reference on the same model opens an audit | Flag results the action space should not allow | All three actions together | Triggered: 176.71 against 190.39 Wh/km; under 17 planted faults no half-budget learner reached the 2% trigger; under F01 at full budget, 3 of 5 seeds did | Applied once after the fact; weakest group under fault injection |

## Does the Audit Catch Faults? {#sec:fault-injection}

The audit was written after one fault, so it could be tuned to that fault alone. It was therefore tested the way mutation analysis tests a test suite [@petrovic2021]: by planting faults and counting the ones it finds. Seventeen faults were written into the corrected model, each a one-line error of the kind that produced the original (Fig. @fig:fault-matrix). F01 is the original fault and F02 its twin on the pack current limit. Others invert an efficiency, drop the series-resistance loss from the bill, ignore the regeneration ceiling, blend or SOC limit, flip the grade, halve the drag, omit the rotating mass, skip the motor power envelope, integrate SOC with the wrong step, or stop charging shed heat back on the comparable scale. Each was installed alone, and each check ran unchanged against it (host-simulated). In Fig. @fig:fault-matrix the left block holds the earlier safeguards, the middle block the four audit groups, and the right block two checks that presume knowing the right answer.

![fig:fault-matrix](paper/figures/fig-fault-matrix.png){width=page}
Caption: Detection of 17 planted faults (rows) by each check (columns).

The safeguards in place before the original fault missed it again. Gate G2 caught 4 of 17, the faults in road load, motoring efficiency and the SOC update, which a replay of logged torque passes through. A repeated run caught none. The unit tests that existed before the fix caught 13 and missed four, among them F01 and F02, the two limits that bill without slowing the car. Comparing the rule-based manager's results with those of the trusted model flagged 7 of 17; under nine faults its US06 energy was unchanged to the last digit, because the rules never drive the model where those faults live.

The audit caught all 17. Group (i), the conservation and limit invariants checked on recorded runs, caught 15. Group (ii), the controller-free sweeps of ceiling, blend and shed, caught 6, including the two that group (i) missed: a ceiling that removes motion but bills the uncapped request (F03), and a blend that no longer changes the bill (F10). Group (iii) caught none, by design, since no planted fault moves arms that a limit does not touch. Group (iv) caught none. A SAC policy was trained on each faulty model, one seed of 100,000 steps, half the budget of the deployed policy, and none finished more than the 2% below the rules that the trigger was set to require. Two came close: under the original fault (F01) the learner used 1.18% less than the rules on US06, and with shed heat no longer charged back (F15) 1.54% less on HWFET, both beyond the 0.16% headroom of Section @sec:ems. The half budget was then removed for the original fault. The policy deployed in the first campaign, replayed with only F01 planted, used 7.22% less than the rules on US06, so the planted fault reproduces the original exploit, and three of five learners trained under F01 at the full 200,000 steps went past the trigger, one of them finding the same 7.22% (host-simulated; Section @sec:s-groupiv). A trigger is only as sensitive as the learner that has to find the fault. No check raised an alarm on the model without a fault.

Two conditions apply. Three faults (F02, F05 and F16) are latent on every standard cycle at the starting SOCs used, since nothing on them drives the pack current limit, the regeneration ceiling or the motor power envelope. They were found only after a synthetic probe was added, a launch to 33 m/s at 4 m/s² and a hard stop at low SOC; without it the audit caught 14 of 17. And the faults, invariants and probe were written by the same authors, after the original fault was known. The result shows that the audit catches errors of this family. It does not estimate its detection rate for faults nobody thought to plant.

Automatically generated mutants test the audit on faults nobody chose [@jia2011]. Standard operators (arithmetic, relational, constant, min-max, unary and logical) applied to every runtime function of the plant gave 243 mutants, each run alone against the unchanged checks (host-simulated). On 67 no output of any scenario changed, so they are equivalent or latent and are left out. Of the other 176 the audit caught 140 (79.5%), 137 without the probe; 12 of these crashed the model, and group (i) alone caught 118. The 36 it missed change the battery resistance and voltage terms, the rotating mass, the sum of road loads, the heater load or the initial state, all in ways that keep the energy account consistent. They are errors in the model's physics, not its bookkeeping, and validation against logged trips, not the audit, is the check for them.

## The Audit on an Open Benchmark {#sec:learningems}

The faults above were planted in the authors' own model. To test the audit on a model nobody here wrote, groups (i) and (ii) were run on the power-split hybrid model of the open LearningEMS benchmark [@wang2025learningems], from its public code at commit 4bbba23 (host-simulated). The code was changed only where it cannot run as published. The model is backward-facing: the speed trace is given, and the model returns fuel, battery power and state of charge for a chosen engine power between 0 and 56 kW. The benchmark's own score is fuel in litres per 100 km plus any SOC deficit converted at the fuel's heating value.

Group (i) found three limits that are computed but not enforced: the pack current and engine torque limits are flagged but enter neither the dynamics nor the score, and the SOC update is clamped at 0 and 1, so an empty pack keeps delivering power. Group (ii), a controller-free all-electric command, emptied the pack and then drew up to 1.40 kWh that was never billed, and on the benchmark's own score it beat the published SAC actor on every cycle (Table @tab:plant-learningems). This is the fault family of Section @sec:artefact: a limit that stops the bill but not the motion. The published policies do not use the clamp, since their training reward keeps SOC between 0.5 and 0.85, so the audit found the fault family in a second, independently written model but not a published result that depends on it. Section @sec:s-learningems gives the detail.


## Limits of Plant Fidelity

The three identified chassis coefficients do not measure what they are named after. The fitted rolling coefficient of 0.01947 is 2.2 times the 0.00878 of a published coastdown test of a 2013 Nissan Leaf [@inl2013leaf]. That is unlikely to be tyre rolling resistance alone; the value probably absorbs drivetrain and brake drag, efficiency-map error and unmodelled load, and the same holds for $c_{d}$ and the rotational factor of 0.1706. The 50 kW regeneration ceiling and the 0.95 drivetrain efficiency are assumptions, and $R_{0}$ sits at its lower bound. Table @tab:plant-validity collects what the validation supports and what it leaves open. Table @tab:plant-validity is host-simulated against logged trips unless stated.

Wh/km values in this paper belong to this model, not to a car. The sensitivity row varied six things one at a time: the published rolling coefficient, a rotational factor of 0, the regeneration ceiling at 0.8 and 1.2 times, and drivetrain efficiency 3 points either side. Each ran on US06 and HWFET, which with the nominal model on both cycles gives 14 runs, with both controllers kept on the nominal model (host-simulated); interactions, the battery resistance and temperature were left alone. The drag coefficient is treated next.

The fitted drag coefficient, 0.2202, is well below the published 0.29, and the two chassis estimates are correlated at -0.87. Fixing $c_{d}$ at 0.29 lowers the rolling coefficient to 1.5 times the coastdown value but fits slightly worse and fails G2 on one validation and one test trip, and with that model as the plant the learned policy still used more energy in all 21 sensitivity runs (host-simulated; Section @sec:s-refit). A coastdown test [@saej2263] would separate the two coefficients; none was available.