# ADDITIONAL DETAIL FOR SECTIONS III TO V {#sec:s-tables}

This section holds tables and detail that support the main paper but are not needed to follow it, in the order of the main paper. Each item is cited at its place there.

## Runs on the Target

Table @tab:platform-ledger counts every energy-comparison run on the target and the reason any run left the analysed set; the run-level list, with source file and seed, is in the repository (Data and Code Availability). Analysed runs include two offset-100 retakes that exceeded 16 dropped frames again and stand, since the rule allows one retake. The earlier campaigns predate the frame rule. One sweep-pick run was cut off by a host restart and taken again; it is the only run in the Other column.

Table: tab:platform-ledger | Energy-comparison runs on the target and the reason any run left the analysed set. | width=col
| Campaign | Attempted | Delay excluded | Set aside, frames | Other | Analysed |
|---|---|---|---|---|---|
| Earlier, faulty model | 36 | 4 | 0 | 0 | 32 |
| Earlier repeat, faulty model | 36 | 4 | 0 | 0 | 32 |
| Corrected, seed offset 0 | 40 | 4 | 4 | 0 | 32 |
| Corrected, seed offset 100 | 31 | 0 | 7 | 0 | 24 |
| Corrected, seed offset 200 | 29 | 0 | 5 | 0 | 24 |
| Speed-estimator blocks | 13 | 0 | 1 | 0 | 12 |
| Sweep pick, seed offset 100 | 13 | 0 | 0 | 1 | 12 |

## Firmware, Real-Time Behaviour and Noise Draws {#sec:s-realtime}

The firmware moved from the vendor framework to the Arduino core, which yields a different binary from the same source, so every gate was measured again: the forecaster took 35.03 ms instead of 36.46 ms and the policy 0.123 ms instead of 0.121 ms when called back to back (worst 0.128 ms over 200 calls). In the campaign loop, called once every 100 ms on core 1, every call took 0.835 to 0.836 ms in every run (target-measured). The weights are constant data read from flash through the cache, and the other tasks run between calls, so cache misses are the likely cause; this was not isolated. Neither figure touches the speed loop on core 0, whose worst computation in the campaigns was 59 to 68 µs. The policy runs in 32-bit floating point; only the forecaster was quantised. When the host link drops, the firmware falls back to the rule-based action after 300 ms (Section @sec:s-sweep). The Arduino image carries radio stacks that nothing starts. The board's supply current was not measured in this study, so no result concerns the power drawn by the microcontroller itself.

Gate G3 was measured over 59,650 control loops, ten minutes, against the target's own clock. On the first Arduino-core run every loop landed within 25 µs of its slot, the worst control computation took 61 µs and no loop missed its deadline.

The frame criterion fails. A frame is one CRC-checked message received by the host; each loop sends a step request and an actuation frame, and diagnostic frames make up the rest, so 59,650 loops gave 121,208 frames. A dropped frame is a reply that misses the 1 ms window. The first run had 9. All 121,208 frames arrived intact; the record attributes the misses to the host operating system answering late in bursts. Torque is ramped down only after more than five consecutive stale steps. That happened once.

Five repeats of the shipped image gave 16, 4, 6, 9 and 9 dropped frames, or 8.8 per run with a Poisson 95% interval of 6.4 to 11.8; the events cluster, so the true interval is wider. Late control steps were 0 in every run, and the criterion was not loosened.

Sensor noise is Gaussian, added to every measured channel of the state frame and not to the speed reference. At the floor its standard deviation is 0.02 m/s on speed, 0.05 m/s² on acceleration, 0.001 on SOC, 0.5 A on current, 0.5 V on voltage, 0.2 °C on ambient and battery temperature, 0.0005 rad on grade and 5 W on auxiliary power; the 3x and 10x levels scale every channel.

In the first corrected campaign seed 0, 1 or 2 is paired with the three levels of each factor, so within a factor the noise level is confounded with the seed, and since the plant and both controllers are deterministic, a repeat with the same seed replays the same noise. The later repeats add seed offsets of 100 and 200, giving three independent draws per condition.

## Criteria Written With Data in Hand {#sec:s-criteria}

Table @tab:supp-gates lists the criteria fixed in advance for the speed estimator and the fault detectors of Section @sec:estimation, in the format of Table @tab:platform-gates; H, P and T mark host-simulated, PIL-evaluated and target-measured outcomes.

Table: tab:supp-gates | Criteria fixed in advance for the supporting results, with date, data seen and outcome. | width=col
| Id | Criterion fixed in advance | Fixed, 2026 | Data seen | Outcome |
|---|---|---|---|---|
| Estimator | Clean energy within 0.2%; clean tracking within 0.005 m/s; half of 10x loss recovered; tracking below 0.1 m/s | 10-06 | No | Pass on the first runs, 0.22% on a second US06 seed; fail (0.0193 against 0.0104 m/s on UDDS); pass; pass (P) |
| Low-pass | Credit filtering in general if low-pass recovers at least as much as Kalman | 10-14 | Kalman arm only | Not met by 0.47 and 0.07 Wh/km, within run spread (P) |
| Detector 1 | No false alarm on a healthy sensor | 10-06 | No | Fail: 1 in 1.26 h with white acceleration noise (P); 162 in one clean cycle with a wandering channel (P) |
| Detector 2 | Every named fault within 0.5 s; under 1 false alarm per clean hour | 10-08 | Training data | Host not met, 551 and 533 of 560 (H); target faults 120 of 120 (P); false alarms 0 in 4.0 clean hours, bound 0.75 per hour, met with the retake rule; 1 in 4.0 h on first attempts, bound 1.19, not shown (P) |
| Detector 2, logs | Same alarm limit on 70 logged trips | 10-14 | First detector only | 10 Hz met, 0.99 per hour, flag up 59%; 100 Hz interpolated fail, 16.2 per hour (H) |

A date before the experiment does not mean that no related data existed. The Data seen column records, from the repository history, whether results bearing on the criterion had been seen when it was written. Four criteria were written with related data in hand. The headroom gaps of the rules on the earlier model were known from week 7, and the rules' ceiling never bound, so the corrected gaps were expected to match. The three-draw test pools the seed-0 draw, which had already shown 11 of 12. The low-pass rule was written after the Kalman estimator had run on the target. For G2, Part A's 50% torque bound was committed in the same commit as the per-trip torque results, including the worst case of 48.6%, and the record does not show that the bound came first (Table @tab:platform-revisions). These criteria are therefore weaker evidence than those fixed blind, and the Data seen column says so.

## Revisions Made After Results Were Seen

Table @tab:platform-revisions records each rule or revision made after results were seen, and the opening of the sealed test trips. The origin of the 16-frame threshold is not recorded; it equals the largest count among the five G3 repeats, but the record does not say it came from them.

Table: tab:platform-revisions | Rules and revisions made after results were seen. | width=page
| Change | Recorded, 2026 | Prompt | Effect |
|---|---|---|---|
| G2 split into three parts | 08-30, 22:58 (criteria 20:39) | Pooled form failed all 7 trips | Thresholds kept; torque bound of 50% added in the commit that holds the torque results (worst 48.6%); 1 of 7 fails |
| Delay settings excluded | 09-21 | Neither arm followed the cycle (25.7 to 43.4 m/s) | Rule: tracking error 1 m/s or more; 4 of 36 runs dropped |
| Re-run above 16 dropped frames | 10-07 | Four rule cells run beside other jobs | 17 energy and 8 fault runs retaken (Table @tab:platform-ledger); 1 clean detector run |
| Deployed policy seed and variant | 09-02; applied again 10-06 | Five trained seeds; no forecaster on the device | Lowest HWFET energy, seed 3 both times; variant without look-ahead channels; US06 not used |
| Plant fix and added checks | 10-06 | Anomalies in campaign tables | 8.28% gain withdrawn; audit of Section @sec:checks added |
| Second fault detector | 10-08 | Logged acceleration did not match the first detector's assumption | Offset state added; criteria recorded with it |
| Pre-submission check, round 1 | 12-04 | Was the policy badly tuned; does the audit catch faults; retraining sweep and fault injection run | Sections @sec:sweep and @sec:fault-injection; no criterion, descriptive |
| Pre-submission check, round 2 | 12-05 | Open the test trips; automatic mutants; reanalysis without retakes; equivalence test with margins of ±0.5% and ±1%; refits | Test trips opened once; all results reported (Sections @sec:results and @sec:validation and the supplementary material); no criterion, descriptive |
| Pre-submission check, round 3 | 12-05 | Battery energy undefined; a seed that may replay the original training; trip gate on the missed mutants | Bound class restated and proved (Section @sec:s-bound-proof); seed-3 learner counted as a replay; G2 run on 36 mutants, 8 caught; no criterion, descriptive |
| Pre-submission check, round 4 | 12-06 | Bound at the high starting charge and downhill; internal loss left out of the bill | Bound computed for the 12 conditions (Section @sec:s-bound-conditions); ranking repeated on open-circuit energy; no criterion, descriptive |
| Specification oracle | 12-06 | 28 mutants escaped the audit and G2 | Oracle written from the stated equations with the mutants known; caught 23 of 28 (Section @sec:s-oracle); no criterion, descriptive |
| Detector 2 clean hours | 12-06 | One clean hour bounded false alarms only below about 3 per hour | 3.0 h more; criterion met with one retake, not without (Section @sec:s-estimation) |

## Parameters of the Vehicle Model

Table @tab:plant-params lists the main parameters of the i3 model and the origin of each value.

Table: tab:plant-params | Main parameters of the i3 model and the origin of each value. | width=col
| Parameter | Value | Origin |
|---|---|---|
| Mass $m$ | 1270 kg | published kerb mass of the 60 Ah i3 (1195 kg) plus a 75 kg driver |
| Frontal area $A$ | 2.38 m² | from published drag area and an assumed drag coefficient |
| Wheel radius, gear ratio | 0.3498 m, 9.665 | from tyre size; published |
| Motor limits | 250 Nm, 125 kW, 1192 rad/s | published; speed limit from the logged maximum plus 2% |
| Motor and inverter efficiency $\eta(T,\omega)$ | 4 x 4 grid, 0 to 250 Nm and 0 to 1151 rad/s, bilinear, clamped at the edges, one map for both directions, 0.86 to 0.93 | identified, training trips |
| Drivetrain efficiency | 0.95 | assumed |
| Rolling coefficient $c_{rr}$ | 0.01947 | identified, training trips |
| Drag coefficient $c_{d}$ | 0.2202 | identified, training trips |
| Rotational factor $\delta$ | 0.1706 | identified, training trips |
| Air density $\rho$, gravity $g$ | 1.2 kg/m³, 9.81 m/s² | standard values |
| Capacity $C_{b}$ | 61.7 Ah | Coulomb counting of logged data |
| Open-circuit voltage $V_{oc}(s)$ | 307.2, 336.0, 348.5, 357.1, 371.5, 388.8, 398.4 V at SOC 0, 0.1, 0.3, 0.5, 0.7, 0.9, 1, linear between | assumed, 96-cell NCA pack |
| Resistance $R_{0}$ | 0.010 ohm at 25 °C, scaled by -0.4% per °C | identified, at lower bound; temperature slope assumed |
| Branch $R_{1}$, $C_{1}$ | 0.01 ohm, 2000 F | assumed |
| Current limits | 350 A discharge, 150 A charge | assumed |
| SOC limits | 0.07 and 0.94 | usable window, 18.8 of 21.6 kWh |
| Regeneration ceiling $\bar{P}_{r}$ | 50 kW | assumed |
| Auxiliary load | 543 W plus 127.3 W per °C below 21 °C; no cooling term | base identified from logged battery power; heating slope fitted |

## Drag and Rolling Resistance {#sec:s-refit}

The drag coefficient is the other half of the rolling-coefficient problem. The fitted $c_{d}$ of 0.2202 is well below the 0.29 published for the i3, and in the free fit the two estimates are correlated at -0.87, so the data trade one against the other. Two refits on the training trips test this (host-simulated). With $c_{d}$ fixed at 0.29 and $A$ at 2.38 m², the rolling coefficient fell to 0.01356, 1.5 times the coastdown value instead of 2.2, at a fit error of 4.39 kW against 4.32 kW; that model failed G2 on one validation trip (SOC error 3.55 points) and on one test trip (2.09 points). With Gaussian priors on the published values ($c_{d}$ 0.29 ± 0.015, $c_{rr}$ 0.0088 ± 0.002), the 127,000 training samples outweighed the priors and every estimate stayed within 0.3% of the free fit ($c_{d}$ 0.2207). The nominal standard errors, 0.0011 on $c_{d}$ and 0.0001 on $c_{rr}$, assume independent residuals and are too small for samples 0.1 s apart. The logs thus prefer low drag and high rolling resistance but separate them poorly; a coastdown test [@saej2263] would settle it, and none was available. The ranking does not depend on which split is right. With the fixed-drag model as the plant, the sensitivity variants above were run again on US06, HWFET and UDDS, 21 runs in all (host-simulated): the learned policy used more energy in every one, by 0.16% to 1.43%.

## Validity of the Vehicle Model

Table @tab:plant-validity collects the evidence on the vehicle model and what each item means for the figures in the main paper.

Table: tab:plant-validity | Validity of the vehicle model and its consequence for the reported figures. | width=col
| Evidence | Result | Consequence |
|---|---|---|
| G2 parts A and B, 7 i3 trips | Pass on 7 of 7 (worst 48.6%, 8.3%) | Torque and battery-power paths fit the logs |
| G2 part C, terminal SOC | 6 of 7; trip B08 2.45 against 2.00 pp | SOC drift over a trip can exceed the bound |
| Ambient envelope | Trip means -3.3 to 10.2 °C, winter only; campaigns at 12 °C | Campaigns sit just above the validated range; cooling load unidentified; ranking held in 63 runs at 0, 5 and 25 °C |
| Transfer, 2013 Nissan Leaf from VED, 89 trips, i3 parameters to refitted chassis | Median trip-energy error 13.4% to 16.9% | Absolute Wh/km uncertain at that scale |
| Rolling coefficient | 2.2 times a published coastdown value | Lumped losses; rule arm on US06 falls from 190.47 to 150.09 Wh/km with the published value |
| One-at-a-time sensitivity, 6 variants on 2 cycles plus nominal | Learned higher in all 14 runs, by 0.12% to 0.81% | Paired ranking held; interactions untested |
| Drag fixed at the published 0.29 | Rolling coefficient 1.5 times coastdown; G2 fails on 1 validation and 1 test trip | Learned higher in all 21 runs, by 0.16% to 1.43% |
| Test trips, opened once | G2 passes on 7 of 7; worst SOC error 1.19 pp | Final test passed; still winter trips only |

## Proof of the Lower Bound {#sec:s-bound-proof}

This section proves the three properties behind the lower bound of the main paper and then the bound itself. The notation is the model's. At step $k$ the speed loop asks for torque $\tau_{k}$, clamped to the motor envelope at machine speed $\omega_{k}$, and the motor map gives the electrical power $P_{e,k}$ of that torque. The manager sets the blend $b_{k}$ in [0, 1], the discharge ceiling $P_{lim,k}$ and the shed fraction $d_{k}$. Braking splits as $P_{r,k} = \max(b_{k} P_{e,k}, -C_{k})$ to the machine and the rest to friction, where $C_{k}$ is the smaller of 50 kW and the charge-current limit times the present open-circuit voltage less the RC-branch drop; $P_{r,k} = 0$ at the upper SOC limit. The pack is asked for

$$ P_{q,k} = P_{m,k} + (1 - d_{k}) P_{a,k} $$ {#eq:s-request}

with $P_{m,k}$ equal to $P_{e,k}$ when the machine drives and to $P_{r,k}$ when it brakes, and the terminal power requested is $\min(P_{q,k}, P_{lim,k})$.

Property 1, the trajectory. Acceleration is wheel force less road load, divided by the effective mass, and wheel force depends on $\tau_{k}$ alone. In braking the model never changes $\tau_{k}$: friction absorbs $P_{e,k} - P_{r,k}$, so the blend moves energy between the pack and the brakes without moving the car. When the machine drives, the model reduces $\tau_{k}$ only if the pack delivers less than $P_{q,k}$, which is excluded in the class. The speed loop sees only speed and the reference, so by induction on $k$ every policy in the class produces the same $\tau_{k}$, speed and distance $D$, and therefore the same $P_{e,k}$.

Property 2, the bill. The current is the lower root of

$$ R_{0} i^{2} - V_{e} i + P = 0 $$ {#eq:s-current}

where $V_{e}$ is the open-circuit voltage less the RC-branch drop and $P$ the requested terminal power. The terminal voltage is $V_{e} - R_{0} i$, so the billed power $(V_{e} - R_{0} i)\, i$ equals $P$ exactly. If the charge-current limit or the upper SOC limit then shrinks a charging current towards zero, the billed power rises, because $V_{e} i - R_{0} i^{2}$ increases with $i$ for every $i < 0$. The billed energy of a step is therefore at least $P_{q,k} \Delta t$. Shed heat is charged back at $d_{k} P_{a,k} \Delta t$, so on the comparable scale a step costs at least $(P_{m,k} + P_{a,k}) \Delta t$, whatever $d_{k}$ is.

Property 3, the recovery. When the machine brakes, $b_{k} \le 1$ and $P_{e,k} < 0$ give $b_{k} P_{e,k} \ge P_{e,k}$, and $C_{k} \le \bar{P}_{r}$ = 50 kW gives $-C_{k} \ge -\bar{P}_{r}$. Hence

$$ P_{m,k} = P_{r,k} \ge \max\left(P^{-}_{e,k}, -\bar{P}_{r}\right) $$ {#eq:s-recovery}

and the same holds with $P_{r,k} = 0$ at the upper SOC limit.

The bound. Adding Property 3 to Property 2 step by step gives a comparable energy of at least $[P^{+}_{e,k} + P_{a,k} + \max(P^{-}_{e,k}, -\bar{P}_{r})] \Delta t$ at every step. By Property 1 every term is the same for every policy in the class, and so is $D$, so the sum divided by $D$ bounds the comparable energy of the whole class from below. Equality needs $b_{k} = 1$, $C_{k}$ not below the braking power and no current clamp, which the constant maximum-recovery policy meets on the four cycles used, since it attains the bound to within $10^{-12}$% (host-simulated). The script that evaluates the bound also compares the speed and torque traces of the rule arm and that policy bit for bit, as a check on Property 1. The rules and the bound give 153.90 and 153.89 Wh/km on HWFET, 167.93 and 167.67 on UDDS, 190.47 and 190.39 on US06, and 175.99 and 175.94 on WLTC class 3b.

## The Bound in Each Condition and the Ranking on Open-Circuit Energy {#sec:s-bound-conditions}

The bound was also computed for each of the 12 conditions of the target comparison, each built as the campaign builds it, with three draws of speed noise (host-simulated; the target also perturbed the other measured channels). Condition names follow Table @tab:ems-repeats. Table @tab:bound-conditions gives the rules' gap to the bound, the share of steps outside the bound's class and the energy difference of the learned policy on two scales. Outside the class means the rules' own ceiling was binding or the maximum-recovery policy met the 350 A discharge limit. Both happen only at low SOC, at ten times the noise floor and with the most aggressive driver; the column gives the share for the rules' ceiling in the worst draw, at most 0.30% of steps, and the discharge limit bound on fewer steps in every run. In those three conditions the maximum-recovery policy came in up to 0.04% under Eq. 7 of the main paper and the rules stayed within 0.05% of it. In all 36 runs the maximum-recovery policy never reached the 150 A charge limit or the upper SOC limit, and at the 0.85 starting charge the SOC never rose above 0.85, so the rules' taper never acted.

Terminal billing leaves out the loss inside the pack. The second scale charges each run with the energy drawn at the open-circuit voltage, $C_{b} \int V_{oc}(s)\, ds$ from the end SOC to the start SOC, plus shed heat, per kilometre. On host runs it matched the step-by-step integral of $V_{oc} i$ to a relative error of $10^{-6}$. The internal loss was 0.29 to 1.75 Wh/km and about the same in both arms, so the ranking held: the learned policy used more in all 12 conditions (median +0.49%, exact two-sided Wilcoxon p = 0.0005) and in 34 of 36 paired runs, against 35 of 36 at the terminals. The run that changed sign was a draw with the 1.25 driver, from +0.02% to -0.001%.

Table: tab:bound-conditions | Rules against the bound, and learned minus rules on terminal and open-circuit energy, per condition. | width=col
| Condition | Rules above bound (%) | Steps outside class | Terminal (%) | Open-circuit (%) |
|---|---|---|---|---|
| UDDS | 0.155 | none | +0.67 | +0.66 |
| HWFET | 0.006 | none | +0.30 | +0.29 |
| Nominal (US06) | 0.043 | none | +0.29 | +0.28 |
| Uphill | 0.018 | none | +0.09 | +0.09 |
| Downhill | 0.140 | none | +6.42 | +6.37 |
| SOC 0.85 | 0.043 | none | +0.59 | +0.59 |
| SOC 0.55 | 0.043 | none | +0.42 | +0.41 |
| SOC 0.25 | 0.045 | 0.25% | +0.26 | +0.26 |
| Noise 3x | 0.043 | none | +0.97 | +0.96 |
| Noise 10x | 0.017 to 0.030 | 0.11% | +4.66 | +4.56 |
| Driver 1.25 | 0.053 | none | +0.42 | +0.41 |
| Driver 1.5 | 0.007 to 0.012 | 0.30% | +0.58 | +0.56 |

## The Audit Checks {#sec:s-checks}

Table @tab:plant-checks gives, for each check of the physical-consistency audit, the actuator path it exercised, what it showed and what it leaves untested. Faulty means the pre-fix model loaded from the version history; every entry is host-simulated.

Table: tab:plant-checks | The physical-consistency audit: purpose, path exercised, result and coverage of each check. | width=page
| Group | Check | Purpose | Path exercised | Observed | Coverage |
|---|---|---|---|---|---|
| (i) Limits and conservation | Traction never exceeds what the battery supplied; a binding limit removes torque | Billed and delivered power must agree | Discharge-power ceiling; pack current limit | Faulty fails; corrected passes four unit tests and one cycle test | Tested |
| (i) Limits and conservation | Regeneration boundary against an oracle that does not call the plant helpers | Braking split, charge-current and SOC limits, terminal-port energy | Regeneration and charging | Seven cases pass on the corrected model | Tested, corrected model only |
| (ii) Controller-free sweep | Constant ceiling held over US06; energy and distance must fall together | A saving must carry a physical cost | Discharge-power ceiling, 5 to 250 kW | Faulty: 8.05 Wh/km at 5 kW, distance unchanged. Corrected: 156.16 Wh/km over 4.453 km | Tested |
| (ii) Controller-free sweep | Same sweep for the regeneration blend and the heater derate | As above | Blend 0 to 1; shed 0 to 0.3 | Silent on the corrected model; flags the planted blend and shed faults | Tested under fault injection |
| (iii) Non-binding invariance | A limit that does not bind leaves every output unchanged | A fix must not move unaffected arms | 250 kW against open ceiling; rule arm; DP reference | Bit-identical; rule arm +0.07% on the target; all 28 stored results reproduced | Tested |
| (iv) Reference anomaly | A learned result well past a feasible reference on the same model opens an audit | Flag results the action space should not allow | All three actions together | Triggered: 176.71 against 190.39 Wh/km; under F01 at full budget, 2 of 4 independent seeds | Applied once after the fact; weakest group |

Table @tab:audit-checklist condenses the audit for use on another plant: what each group needs, what it must show to pass, and how long it took for this model on the host laptop (host-simulated).

Table: tab:audit-checklist | The four audit groups as a checklist for another plant model. | width=col
| Group | Needs | Pass condition | Time |
|---|---|---|---|
| (i) Limits and conservation | Plant; standard cycles and the launch-and-stop probe | Traction within supplied power less auxiliary load; a binding limit removes torque; regeneration within its limits | 42 s |
| (ii) Controller-free sweeps | Plant only; each command held constant | A lower bill comes with less motion or another physical cost | 31 s |
| (iii) Non-binding invariance | Plant only; a limit above any demand | Every output bit-identical | 5 s |
| (iv) Reference trigger | One trained policy; rules or a feasible reference | Learned within 2% of the rules | One training run, 8 to 47 min |

## The Reference Trigger at Full Budget {#sec:s-groupiv}

The half budget was then removed, for the original fault. Replayed on the corrected model with only F01 planted, the policy deployed in the first campaign used 7.22% less than the rules on US06 at a tracking error of 0.001 m/s, and 0.13% more on the clean model, so the planted fault reproduces the original exploit. Five learners trained under F01 at the full 200,000 steps used 7.22%, 2.50% and 2.24% less than the rules on US06 for three seeds, which fires the trigger, and 0.48% less and 0.81% more for the other two. Seed 3, the seed of the deployed policy, gave 176.7133704505 Wh/km on US06 and 154.0674253413 on HWFET, equal to every digit to the policy of the first campaign replayed under F01. Same seed, same settings and a fault that restores the old model's behaviour mean the run almost certainly repeated the original training, so it is a replay, not an independent finding; its weights were not kept, and the identity rests on these two scores. Two of the four independent seeds fired the trigger. The same seed trained on the clean model used 0.36% more than the rules, so the trigger did not fire falsely (host-simulated). A trigger is only as sensitive as the learner that has to find the fault: at full budget it caught the original fault in two of four independent seeds, three of five counting the replay, and on faults the training cycles never exercise (F02, F05, F06 and F13) the learner was bit-identical to the one trained on the clean model.

## Mutation Score Under Three Counting Conventions {#sec:s-mutation-score}

A crash of the model under a mutant can be read as a catch, as a miss or as no result. Table @tab:mutation-score gives the audit's score under each reading, with and without the launch-and-stop probe; the main paper counts a crash as caught. All 12 crashes occurred on the standard scenarios, so the probe does not change them (host-simulated).

Table: tab:mutation-score | Audit mutation score under three counting conventions, with and without the probe. | width=col
| Convention | With probe | Without probe |
|---|---|---|
| Crash counts as caught | 140 of 176 (79.5%) | 137 of 176 (77.8%) |
| Crash counts as missed | 128 of 176 (72.7%) | 125 of 176 (71.0%) |
| Crashes left out | 128 of 164 (78.0%) | 125 of 164 (76.2%) |

## The Mutants That Escaped the Audit and the Trip Gate {#sec:s-oracle}

Of the 28 mutants that escaped both the audit and gate G2, 17 moved G2's outputs but stayed inside its tolerances, among them all 11 in the battery model, and 11 changed nothing that G2 reads. The five the oracle missed change the model only between zero and 1 W of motor power, or make the torque reduction of the fix run when the pack is not short, where it returns the requested torque. Table @tab:oracle lists, by plant module, the 28 mutants that escaped both the audit and gate G2, and how many two further checks caught. The specification oracle (`scripts/spec_oracle.py`) writes out again each equation of Section III-A of the main paper, from the paper and the parameter file, and compares the code with it to $10^{-9}$ relative. Each function is checked on 4,000 random inputs across the operating envelope, with SOC, speed, torque and temperature drawn past their limits and onto their edges. The plant step is checked as a whole on the same number of states: current, terminal voltage and power, the braking split, acceleration, speed, distance, the battery state and the billed energy. Where the pack falls short, the torque the model makes may be checked only for its properties (no more than requested, within the power available, and near that power), because the code finds it by iteration. The unmutated model passes with no disagreement (host-simulated).

The oracle caught 23 of the 28. One of them, a heater-load mutant that divides by the temperature deficit, crashed it above the 21 °C setpoint; the audit's scenarios all ran at 12 °C. The five it missed are two that move a sign test from zero to 1 W of motor power and three that change the $10^{-9}$ tolerance, or the factor, of the test that starts the torque reduction; there the reduction returns the requested torque. It also flagged 26 of the 67 mutants that changed no scenario output, which differ from the stated equations only where the scenarios never go.

The second check is G2 itself with each statistic, and the trip energy and power errors, held to the model's own worst value over the 14 validation and test trips, the tightest uniform gate the model still passes (`scripts/rev_g2_tight.py`). Its thresholds are set on the model being tested with no margin, so it is an optimistic limit for any trip gate on these trips. It caught 5 of the 28.

Table: tab:oracle | Mutants that escaped the audit and gate G2, by plant module, and how many each further check caught. | width=col
| Module | Escaped | Oracle | G2 at tightest |
|---|---|---|---|
| Plant step and reset | 8 | 4 | 0 |
| Battery | 11 | 11 | 2 |
| Braking split | 2 | 2 | 0 |
| Road load | 2 | 2 | 2 |
| Motor | 2 | 1 | 1 |
| Auxiliary load | 3 | 3 | 0 |
| All | 28 | 23 | 5 |

## The Audit on LearningEMS {#sec:s-learningems}

The code was changed only where it cannot run as published: placeholder data paths were filled in, and an interpolation routine that current SciPy has removed was replaced by bilinear interpolation clamped at the grid edge.

Group (i) found three limits that are computed but not enforced. The model flags operation beyond the pack current limit and the engine torque limit, but the flag enters neither the dynamics nor the reward. The SOC update is clamped at 0 and 1, so a pack driven empty keeps delivering power without changing its charge. And the battery current is computed with a fixed 0.8 Ω in place of twice the internal resistance, which understates current, and so the SOC change, by 2.1% to 10.7% over SOC 0.4 to 0.9.

Group (ii) shows what the clamp is worth. Table @tab:plant-learningems compares a constant engine command of zero, with no controller in the loop, with the SAC actor the benchmark publishes for each cycle. The all-electric command emptied the pack and drove the rest of each cycle with SOC pinned at zero, drawing up to 1.40 kWh that was never billed, and on the benchmark's own score it beat the published policy on every cycle. This is the fault family of Section @sec:artefact: a limit that stops the bill but not the motion.

Table: tab:plant-learningems | Controller-free all-electric command against the published SAC actor in the LearningEMS hybrid model. | width=col
| Cycle | Score, constant 0 (L/100 km) | Score, published SAC (L/100 km) | Energy drawn at SOC 0 (kWh) | SAC steps over current / engine limit |
|---|---|---|---|---|
| WLTC | 0.35 | 4.94 | 1.40 | 52 / 94 of 1,800 |
| NEDC | 0.67 | 3.70 | 0.38 | 2 / 69 of 1,219 |
| Guiyang | 0.83 | 3.25 | 0.33 | 2 / 29 of 1,279 |

The published policies do not use the clamp. Their training reward penalises SOC outside 0.5 to 0.85, and none of them reached SOC 0. They did run past the current limit by up to 40% and the engine limit by up to 5.0 N·m on up to 5.7% of steps, which the score does not see. The audit therefore found the fault family in a second, independently written model, but it did not find that a published result depends on it. Only the hybrid model was examined, and the benchmark's reported results may use a score other than the one in its code.

## Settings of the Learned Policy

In Table @tab:ems-hyper, library values are defaults of the Stable-Baselines3 SAC class and the others are set in the training script.

Table: tab:ems-hyper | Settings of the learned policy and the rule-based manager. | width=col
| Item | Value | Origin |
|---|---|---|
| Actor and critic hidden layers | 64, 64 | script; 4,931 actor parameters |
| Learning rate | 0.0003 | library default |
| Batch size, replay buffer | 256, 1,000,000 | library default |
| Discount, soft-update rate | 0.99, 0.005 | library default |
| Entropy coefficient | automatic | library default |
| Steps before learning starts | 1,000 | script |
| Training steps, seeds | 200,000, 5 | script |
| Episode length | 300 outer steps (30 s) | script default |
| Reward: energy, shed heat | 1.0 per Wh each | script |
| Reward: tracking | 5.0 per m²/s² | script |
| Reward: current, low SOC | 2.0 per A s over limit; 50 per unit SOC below floor plus 0.02 | script |
| Rule thresholds | see text | judgement; two equal plant limits |
## Reanalysis of the Corrected Campaign {#sec:s-reanalysis}

Three qualifications bound what the test shows. The 12 conditions are one-factor-at-a-time variations around US06, chosen by design, not sampled from a population of driving conditions, so the inference covers these 12 conditions and does not generalise to others. With n = 12, p = 0.0005 is the smallest value the exact test can return: it says that every condition mean was positive, not that the effect is large. And the effect is about the size of the platform's run-to-run spread: the median paired difference of 0.50% compares with a median of 0.29% and a largest value of 0.67% for the rule arm's own spread across the three draws of a condition, and the mean difference exceeds that spread in 8 of the 12 conditions. An exact Wilcoxon version of the two one-sided tests (TOST) procedure [@schuirmann1987; @wellek2010] asks the converse question, whether the arms are equivalent. The margins were chosen on 2026-12-05 with the three-draw results in hand (Table @tab:platform-revisions). At margins of ±0.5% and ±1% equivalence is not shown (upper one-sided p = 0.66 and 0.12), because of the downhill and 10x-noise conditions. Without those two the median falls to 0.42%, the learned arm is still higher in 10 of 10 (p = 0.002), and equivalence within ±1% is shown (p = 0.001) but not within ±0.5% (PIL-evaluated). On the ten ordinary conditions, then, the learned policy is within 1% of the rules and measurably worse; on the two stressed conditions it is several percent worse.

The retake rule and the delay exclusion were both set after results were seen, and the learned arm needed more retakes among the 24 new runs. The test was therefore repeated with neither. Using the first attempt of every cell, whatever its dropped frames, the learned policy is higher in 12 of 12 conditions (median +0.57%, p = 0.0005) and in 31 of 36 paired runs. Adding the two delay conditions of the single-draw campaign, where neither arm followed the cycle (tracking errors of 25.7 to 43.4 m/s) and the differences were +8.2% and -5.7%, gives 13 of 14 (p = 0.009). Over all three draws, first attempts above 16 dropped frames were equally frequent in the two arms, 8 of 36 each, and the median count was lower for the learned arm (4 against 10); four of the rule arm's eight were runs made beside other host jobs. The 8 against 4 among the new runs is therefore not an arm effect that the records support, and frames are unrelated to the energy difference (r = -0.03). The policy acts deterministically at evaluation (the mean action of the trained actor), so no evaluation-time action noise enters the comparison. Table @tab:ems-repeats gives means of three draws per arm; Diff. is the mean of the three per-draw differences, which differs from the ratio of the two means only in the third decimal, and the range is (max - min)/min of each arm. Nominal is the US06 setting of the driving-cycle factor, with seeds 2, 102 and 202. Its rule mean equals that of SOC 0.55 to two decimals by coincidence: the per-draw values are 191.41, 190.98 and 190.67 Wh/km against 191.00, 190.81 and 191.24. The 95% interval for the median is a percentile bootstrap over the 12 condition means with 20,000 resamples.

## Retraining Sweep on the Target, and Link Loss {#sec:s-sweep}

The retraining sweep of Section @sec:sweep is shown in Fig. @fig:sac-sweep; each point is one seed, and a positive value means the learned policy used more energy (host-simulated, corrected model).

![fig:sac-sweep](paper/figures/fig-sac-sweep.png){width=col}
Caption: Learned minus rule-based energy for 23 retrained policies on four cycles.

Under the selection rule of the deployed policy, lowest HWFET gap with US06 unseen, the pick is the discount-0.9 policy of seed 11 (+0.02% on HWFET); sweep seeds are numbered from 10 so that none repeats seeds 0 to 4 of the retraining in Algorithm 3 of the main paper. That policy was flashed and run on the target over the 12 distinct conditions with the first set of new noise draws (seed offset 100), paired with the rule arm of the same draws (PIL-evaluated). It used more energy than the rules in 11 of 12 conditions (median +1.15%, exact Wilcoxon p = 0.002), against a median of +0.65% for the deployed policy on the same draws; the one condition below the rules, uphill at -0.40%, came with a tracking error of 0.67 m/s against 0.015 m/s. Its host advantage did not survive sensor noise and the downhill grade, where it used 9.79% and 16.08% more. Every control step met its deadline, and no run exceeded 13 dropped frames. Better tuning narrowed the gap to the rules without reversing it, as the lower bound predicts for a policy that tracks as the rules do.

When the host link drops, the firmware falls back to the rule-based action inside the speed loop after 300 ms and ramps torque to zero after 50 ms without vehicle state. Swept over outages of 0.2 to 10 s on US06 (PIL-evaluated), this handling gave a larger worst speed error than holding the last command up to 4 s (6.67 against 3.73 m/s at 4 s) and a smaller one from 5 s (7.40 against 7.97 m/s; 13.3 against 18.2 m/s at 10 s). It is a behaviour with a stated cost, not a safety measure.

## Speed Planning {#sec:s-planning}

Headroom appears once the vehicle may choose its own speed. In a host-simulated study with the driver removed, each standard cycle became a route that kept its distance, stops, speed limits and arrival time within 1%. A DP planner [@bellman1957] with a price on time, run in 10 m steps over the whole route and driven through the full model with the rule-based manager, saved 10.4% against the US06 cycle as driven and 1.2% against HWFET. Held within a corridor of 25 m around the recorded drive, as a surrogate for traffic, the US06 saving fell to 5.1%; at 100 m it was 9.7%. A 300 m receding horizon kept most of the saving (9.5%), and a student network trained on the planner's solutions kept almost none (0.03%). These are planning-model results on an empty road with one run per route, nothing ran on the target, and the planner solves its own energy model, so the figures are a reference for where a learned method could be tested, not a claim about one.
