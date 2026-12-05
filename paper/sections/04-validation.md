# VALIDATION {#sec:validation}

Every result of Section @sec:results is a model figure, so it is only as good as the model and the checks behind it. This section reports the criteria fixed in advance, the model's fit to logged trips, the reproducibility of the target campaigns, the audit under planted faults and automatic mutants, the audit on an independent benchmark model, and the sensitivity of the ranking to the model's uncertain parameters.

## Criteria Fixed in Advance

Table @tab:platform-gates holds the criteria of the main results with dates in 2026; two are missed and one is met only in part. The five criteria of the supporting results, four of them missed, are in Table @tab:supp-gates. A date before the experiment does not mean that no related data existed: the Data seen column records, from the repository history, whether results bearing on the criterion had been seen when it was written, and Section @sec:s-criteria explains the four criteria written with related data in hand. A ridge regression passed G4 before any proposed forecaster existed. In Table @tab:platform-gates, H marks a host-simulated outcome, P a PIL-evaluated one and T a target-measured one. Table @tab:platform-revisions lists every rule or revision made after results were seen.

Table: tab:platform-gates | Criteria fixed in advance, with the date of each record, whether related data had been seen, and the outcome. | width=page
| Id | Criterion fixed in advance | Fixed | Data seen | Outcome |
|---|---|---|---|---|
| G1 | 0.1 M multiply-accumulates in 20 ms or less | 08-30 | No | Pass: 3.30 ms (T) |
| G2 | Power RMSE within 10% of mean; final SOC within 2 points | 08-30 | Part A bound: yes | Validation: fail on 1 of 7 trips, SOC 2.45 (H). Test, opened 12-05: pass on 7 of 7 (H) |
| G3 | Period jitter at the 99th percentile 1 ms or less; zero dropped frames in 10 min | 08-30 | No | Jitter pass, 25 µs; frames fail, 4 to 16 per run (T) |
| G4 | RMSE at 3 s 10% below persistence | 08-30 | No | Pass: 14.5% for the weakest model (H) |
| G5 | 40 ms or less; model plus arena 300 KB or less | 08-30 | No | Partial: 36.46 ms and 28,894 B pass; converted model not run on target (T) |
| Ablations | Null result accepted for physics loss and forecast inputs | 08-30 | No | Both null (H) |
| Headroom | Rules within 0.5% of the DP reference, corrected plant | 10-14 | Yes, earlier model | Met: 0.01% to 0.16% (H); the same gaps hold against the lower bound (H) |
| Sensitivity | Sign of learned minus rules unchanged in every plant variant | 10-14 | Nominal model only | Met: learned worse in 14 of 14 runs (H) |
| Three draws | Learned higher if exact Wilcoxon p < 0.05 over 12 conditions | 10-14 | Yes, seed-0 draw | Met: 12 of 12, p = 0.0005 (P) |

The retake rule and the delay exclusion were set after results were seen, so the main test was repeated with neither: on first attempts the learned policy is higher in 12 of 12 conditions (median +0.57%, p = 0.0005), and with the two delay conditions added in 13 of 14 (p = 0.009). Dropped frames were equally frequent in the two arms on first attempts and are unrelated to the energy difference (r = -0.03).

## Model Against Logged Trips {#sec:g2-results}

Thirty-three of the 70 trips passed the eligibility tests, all in winter, so the validated envelope has a mean ambient temperature from -3.3 to 10.2 °C; they were split 19, 7 and 7. Gate G2's original single criterion failed all seven validation trips without saying which part of the model was at fault, so it was split into the three parts of Algorithm @alg:g2 with both original thresholds kept. The gate fails on Part C. Parts A and B pass on 7 of 7 validation trips (worst case 48.6% and 8.3%), and Part C on 6 of 7, with a median of 0.19 pp; trip B08 misses by 2.45 pp against 2.00 pp, and the bound was kept. The 50% bound of Part A was committed with these torque results, so it is not blind.

The seven sealed test trips, opened once on 2026-12-05 and scored with the same code and parameters, pass all three parts: worst cases 29.5% (Part A), 7.8% (Part B) and 1.19 pp (Part C), with a median SOC error of 0.66 pp and trip-energy errors of 2.2% to 7.3% of both signs (host-simulated). Part A's worst case sits well inside its bound, the first test of that bound on data it was not written beside.

## Reproducibility on the Target

On the target, across 16 valid settings, the corrected rule arm differed from the repeat campaign on the faulty model by +0.07% on average (95% interval -0.03 to +0.17%), 0.46% at worst, against 0.57% at worst between two campaigns that differed only in the day (PIL-evaluated). Since the fix cannot move an arm whose ceiling never binds, this is the run-to-run floor of the platform. In the three-draw repeats the rule arm reproduced its first campaign within 0.57% (median 0.15%). The learned arm dropped more frames: 8 of its 24 new runs exceeded 16 and were retaken, against 4 for the rules; two retakes, at 23 and 55, stand under the rule.

## Does the Audit Catch Faults? {#sec:fault-injection}

The checks of Algorithm @alg:audit were all written after the fault, and none was a gate fixed in advance; Table @tab:plant-checks gives the path each exercised, what it showed and what it leaves untested.

Seventeen faults were planted one at a time (Algorithm @alg:faults; Fig. @fig:fault-matrix). F01 is the original fault and F02 its twin on the pack current limit. Others invert an efficiency, drop the series-resistance loss from the bill, ignore the regeneration ceiling, blend or SOC limit, flip the grade, halve the drag, omit the rotating mass, skip the motor power envelope, integrate SOC with the wrong step, or stop charging shed heat back. In Fig. @fig:fault-matrix the left block holds the earlier safeguards, the middle block the four audit groups, and the right block two checks that presume knowing the right answer.

![fig:fault-matrix](paper/figures/fig-fault-matrix.png){width=page}
Caption: Detection of 17 planted faults (rows) by each check (columns).

The safeguards in place before the original fault missed it again. Gate G2 caught 4 of 17, the faults in road load, motoring efficiency and the SOC update, which a replay of logged torque passes through. A repeated run caught none. The unit tests that existed before the fix caught 13 and missed four, among them F01 and F02, the two limits that bill without slowing the car. Comparing the rule-based manager's results with those of the trusted model flagged 7 of 17; under nine faults its US06 energy was unchanged to the last digit, because the rules never drive the model where those faults live.

The audit caught all 17. Group (i) caught 15. Group (ii) caught 6, including the two that group (i) missed: a ceiling that removes motion but bills the uncapped request (F03), and a blend that no longer changes the bill (F10). Group (iii) caught none, by design. Group (iv) caught none at half training budget, as Section @sec:sweep reports, and the original fault in 3 of 5 seeds at full budget; a trigger is only as sensitive as the learner that has to find the fault. No check raised an alarm on the model without a fault. Three faults (F02, F05 and F16) are latent on every standard cycle at the starting SOCs used, and were found only after the launch-and-stop probe was added; without it the audit caught 14 of 17.

The planted faults show that the audit catches errors of this family, not its rate on faults nobody thought to plant. The automatic mutants estimate that rate. The operators gave 243 mutants. On 67 no output of any scenario changed, so they are equivalent or latent and are left out. Of the other 176 the audit caught 140 (79.5%), 137 without the probe; 12 of these crashed the model, and group (i) alone caught 118 (host-simulated). The 36 it missed change the battery resistance and voltage terms, the rotating mass, the sum of road loads, the heater load or the initial state, all in ways that keep the energy account consistent. They are errors in the model's physics, not its bookkeeping, and validation against logged trips, not the audit, is the check for them.

## The Audit on an Open Benchmark {#sec:learningems}

Groups (i) and (ii) ran on the LearningEMS hybrid model from its public code at commit 4bbba23 (host-simulated). The model is backward-facing: the speed trace is given, and the model returns fuel, battery power and SOC for a chosen engine power between 0 and 56 kW. The benchmark's own score is fuel in litres per 100 km plus any SOC deficit converted at the fuel's heating value.

Group (i) found three limits that are computed but not enforced: the pack current and engine torque limits are flagged but enter neither the dynamics nor the score, and the SOC update is clamped at 0 and 1, so an empty pack keeps delivering power. Group (ii), a controller-free all-electric command, emptied the pack and then drew up to 1.40 kWh that was never billed, and on the benchmark's own score it beat the published SAC actor on every cycle (Table @tab:plant-learningems). This is the fault family of Section @sec:mechanism: a limit that stops the bill but not the motion. The published policies do not use the clamp, since their training reward keeps SOC between 0.5 and 0.85, so the audit found the fault family in a second, independently written model but not a published result that depends on it (Section @sec:s-learningems).

## Plant Fidelity and Sensitivity of the Ranking {#sec:fidelity}

The three identified chassis coefficients do not measure what they are named after. The fitted rolling coefficient of 0.01947 is 2.2 times the 0.00878 of a published coastdown test of a 2013 Nissan Leaf [@inl2013leaf]; the value probably absorbs drivetrain and brake drag, efficiency-map error and unmodelled load, and the same holds for $c_{d}$ and the rotational factor of 0.1706. The 50 kW regeneration ceiling and the 0.95 drivetrain efficiency are assumptions, and $R_{0}$ sits at its lower bound. Table @tab:plant-validity collects what the validation supports and what it leaves open.

The ranking survives these uncertainties. In the six one-at-a-time variants, each on US06 and HWFET, the learned policy used more energy than the rules in 14 of 14 runs (host-simulated), meeting the sensitivity criterion. The fitted drag coefficient, 0.2202, is well below the published 0.29, and the two chassis estimates are correlated at -0.87. Fixing $c_{d}$ at 0.29 lowers the rolling coefficient to 1.5 times the coastdown value but fits slightly worse and fails G2 on one validation and one test trip; with that model as the plant the learned policy still used more energy in all 21 sensitivity runs (Section @sec:s-refit). At 0, 5 and 25 °C, each with the seven plant variants on US06, HWFET and UDDS, it used more energy in all 63 runs, by 0.11% to 2.46% (host-simulated), though the 25 °C runs carry no cooling load.

The audit and the trip validation answer different questions. Simulation practice has long separated verification, whether the code solves the equations it claims to, from validation against data [@oberkampf2010; @sargent2013]. Here the two were run together: the model passed validation against logged trips, and that pass was read as if it covered the code paths that only a controller exercises. A learned controller, unlike a hand-written one, searches for exactly the paths validation left untested, so the verification step cannot be skipped once a learner is in the loop.
