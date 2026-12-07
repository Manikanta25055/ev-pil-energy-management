# VALIDATION {#sec:validation}

Every result of Section @sec:results is only as good as the model and the checks behind it.

## Criteria Fixed in Advance

Table @tab:platform-gates holds the criteria of the main results with dates in 2026; two are missed, G2 on validation and G3 on frames, and G5 is met only in part. The five criteria of the supporting results, four of them missed, are in Table @tab:supp-gates. The Data seen column records, from the repository history, whether related results had been seen when a criterion was written (Section @sec:s-criteria). A ridge regression passed G4 before any proposed forecaster existed. In Table @tab:platform-gates, H marks a host-simulated outcome, P a PIL-evaluated one and T a target-measured one. Table @tab:platform-revisions lists every rule or revision made after results were seen; the two that bear on the main test, the delay exclusion and the 16-frame retake rule, are removed in the check below.

Table: tab:platform-gates | Criteria fixed in advance, with the date of each record, whether related data had been seen, and the outcome. | width=page
| Id | Criterion fixed in advance | Fixed, 2026 | Data seen | Outcome |
|---|---|---|---|---|
| G1 | 0.1 M multiply-accumulates in 20 ms or less | 08-30 | No | Pass: 3.30 ms (T) |
| G2 | Torque RMSE within 50% of its standard deviation; power RMSE within 10% of mean; final SOC within 2 points | 08-30 | Part A bound: yes | Validation: fail on 1 of 7 trips, SOC 2.45 (H). Test, opened 12-05: pass on 7 of 7 (H) |
| G3 | Period jitter at the 99th percentile 1 ms or less; zero dropped frames in 10 min | 08-30 | No | Jitter pass, 25 µs; frames fail, 4 to 16 per run (T) |
| G4 | RMSE at 3 s 10% below persistence | 08-30 | No | Pass: 14.5% for the weakest model (H) |
| G5 | 40 ms or less; model plus arena 300 KB or less | 08-30 | No | Partial: 36.46 ms (35.03 ms, final build) and 28,894 B pass; converted model not run on target (T) |
| Ablations | Null result accepted for physics loss and forecast inputs | 08-30 | No | Both null (H) |
| Headroom | Rules within 0.5% of the DP reference, corrected plant | 10-14 | Yes, earlier model | Met: 0.006% to 0.16% (H); the same gaps hold against the lower bound (H) |
| Sensitivity | Sign of learned minus rules unchanged in every plant variant | 10-14 | Nominal model only | Met: learned worse in 14 of 14 runs (H) |
| Three draws | Learned higher if exact Wilcoxon p < 0.05 over 12 conditions | 10-14 | Yes, seed-0 draw | Met: 12 of 12, p = 0.0005 (P) |

The retake rule and the delay exclusion were set after results were seen, so the main test was repeated with neither: on first attempts the learned policy is higher in 12 of 12 conditions (median +0.57%, p = 0.0005), and with the two delay conditions added in 13 of 14 (p = 0.009). Frames are unrelated to the energy difference (r = -0.03).

## Model Against Logged Trips {#sec:g2-results}

Thirty-three of the 70 trips passed the eligibility tests, all in winter, so the validated envelope has a mean ambient temperature from -3.3 to 10.2 °C; they were split 19, 7 and 7. Gate G2's original single criterion failed all seven validation trips without saying which part of the model was at fault, so it was split into the three parts of Algorithm @alg:g2 with both original thresholds kept. The gate fails on Part C. Parts A and B pass on 7 of 7 validation trips (worst case 48.6% and 8.3%), and Part C on 6 of 7, with a median of 0.19 pp; trip B08 misses by 2.45 pp against 2.00 pp, and the bound was kept. The 50% bound of Part A was committed with these torque results, so it is not blind.

The seven sealed test trips, opened once on 2026-12-05 and scored with the same code and parameters, pass all three parts: worst cases 29.5% (Part A), 7.8% (Part B) and 1.19 pp (Part C), with a median SOC error of 0.66 pp and trip-energy errors of 2.2% to 7.3% of both signs (host-simulated). Part A's worst case sits inside its bound, the first test of that bound on data it was not written beside.

## Reproducibility on the Target

On the target, across 16 valid settings, the corrected rule arm differed from the repeat campaign on the faulty model by +0.07% on average (95% interval -0.03 to +0.17%), 0.46% at worst, against 0.57% at worst between two campaigns that differed only in the day (PIL-evaluated). Since the fix cannot move an arm whose ceiling never binds, this is the run-to-run floor of the platform. In the three-draw repeats the rule arm reproduced its first campaign within 0.57% (median 0.15%). Among the 24 new runs of each arm, 8 learned and 4 rule runs exceeded 16 dropped frames and were retaken. Over all 36 first attempts the arms are level at 8 each, so the records do not support an arm effect (Section @sec:s-reanalysis).

## Does the Audit Catch Faults? {#sec:fault-injection}

The checks of Algorithm @alg:audit were all written after the fault, and none was a gate fixed in advance; Table @tab:plant-checks gives the path each exercised, what it showed and what it leaves untested.

Seventeen faults were planted one at a time (Algorithm @alg:faults; Fig. @fig:fault-matrix). F01 is the original fault and F02 its twin on the pack current limit. The others, named in the rows of Fig. @fig:fault-matrix, break an efficiency, the billing voltage, a regeneration limit, the grade, the drag, the rotating mass, the motor envelope, the SOC step or the charge for shed heat. In Fig. @fig:fault-matrix the left block holds the earlier safeguards and the middle block the four audit groups, with group (iv) at half training budget since the full budget was run for F01 only. The right block holds two checks that presume knowing the right answer. A marked cell is a catch and a blank one a miss.

![fig:fault-matrix](paper/figures/fig-fault-matrix.png){width=page}
Caption: Detection of 17 planted faults (rows) by each check (columns), with the learner trigger of group (iv) at half training budget.

The safeguards in place before the original fault missed it again. Gate G2 caught 4 of 17, the faults in road load, motoring efficiency and the SOC update, which a replay of logged torque passes through. A repeated run caught none. The unit tests that existed before the fix caught 13 and missed four, among them F01 and F02, the two limits that bill without slowing the car. Comparing the rule-based manager's results with those of the trusted model flagged 7 of 17; under nine faults its US06 energy was unchanged to the last digit, because the rules never drive the model where those faults live.

The audit caught all 17. Group (i) caught 15. Group (ii) caught 6, including the two that group (i) missed: a ceiling that removes motion but bills the uncapped request (F03), and a blend that no longer changes the bill (F10). Group (iii) caught none, by design. Group (iv) caught none at half training budget, as Section @sec:sweep reports, and the original fault in 2 of 4 independent seeds at full budget; a trigger is only as sensitive as the learner that has to find the fault. No check raised an alarm on the model without a fault. Three faults (F02, F05 and F16) are latent on every standard cycle at the starting SOCs used, and were found only after the launch-and-stop probe was added; without it the audit caught 14 of 17.

The planted faults show that the audit catches errors of this family, not its rate on faults nobody thought to plant; automatic mutants estimate that rate. Of 243 mutants, 67 changed no output of any scenario and are left out as equivalent or latent. Of the other 176 the audit caught 140 (79.5%), counting the 12 that crashed the model as caught, or 128 of 164 (78.0%) with the crashes left out of both counts. Table @tab:mutation-score gives every convention, with and without the probe. Group (i) alone caught 118 (host-simulated). The 36 it missed change battery, rotating-mass, road-load, heater or initial-state terms in ways that keep the energy account consistent: errors of physics, not bookkeeping. Gate G2, unchanged, caught 8 of them over the 7 validation and 7 test trips, seven in road load and one in regeneration. Of the 28 it missed, 17 moved its outputs but stayed inside its tolerances, among them all 11 in the battery model, and 11 changed nothing that G2 reads. Together the audit and G2 caught 148 of 176 (84.1%), and 28 escaped both (host-simulated).

A specification oracle, written after the mutants were known, restates each equation of Section @sec:plant without calling the plant's own helpers. It compares the code with that restatement on 4,000 random inputs per function, on the edges of every limit and on whole plant steps (Section @sec:s-oracle). It passes the unmutated model and caught 23 of the 28, one by crashing, including all 11 battery mutants. The five it missed change the model only between zero and 1 W of motor power, or make the torque reduction of the fix (Section @sec:mechanism) run when the pack is not short, where it returns the requested torque; their largest effect on any G2 output was $6\times10^{-6}$ relative. With the three layers, 171 of 176 mutants (97.2%) were caught; G2 with every tolerance tightened to the model's own worst trip caught 5 of the 28. The oracle finds code that departs from the stated equations, not errors in the equations themselves.

## The Audit on an Open Benchmark {#sec:learningems}

Groups (i) and (ii) ran on the LearningEMS hybrid model from its public code at commit 4bbba23 (host-simulated). The model is backward-facing: the speed trace is given, and the model returns fuel, battery power and SOC for a chosen engine power between 0 and 56 kW. The benchmark's own score is fuel in litres per 100 km plus any SOC deficit converted at the fuel's heating value.

Group (i) found three limits that are computed but not enforced: the pack current and engine torque limits are flagged but enter neither the dynamics nor the score, and the SOC update is clamped at 0 and 1, so an empty pack keeps delivering power. Group (ii), a controller-free all-electric command, emptied the pack and then drew up to 1.40 kWh that was never billed, and on the benchmark's own score it beat the published SAC actor on every cycle (Table @tab:plant-learningems). This is the fault family of Section @sec:mechanism: a limit that stops the bill but not the motion. The published policies do not use the clamp, since their training reward keeps SOC between 0.5 and 0.85, so the audit found the fault family in a second, independently written model but not a published result that depends on it (Section @sec:s-learningems). The clamp was reported to the benchmark's maintainers on 2026-12-06 (LearningEMS issue #1).

## Plant Fidelity and Sensitivity of the Ranking {#sec:fidelity}

The three identified chassis coefficients do not measure what they are named after. The fitted rolling coefficient of 0.01947 is 2.2 times the 0.00878 of a published coastdown test of a 2013 Nissan Leaf [@inl2013leaf]; the value probably absorbs drivetrain and brake drag, efficiency-map error and unmodelled load, and the same holds for $c_{d}$ and the rotational factor of 0.1706. The 50 kW regeneration ceiling and the 0.95 drivetrain efficiency are assumptions, and $R_{0}$ sits at its lower bound. Table @tab:plant-validity collects what the validation supports and what it leaves open. Absolute Wh/km figures are properties of this model and should not be compared with measured i3 consumption: with the published rolling coefficient the rule arm's US06 energy falls from 190.47 to 150.09 Wh/km.

The ranking survives these uncertainties. In the nominal model and its six one-at-a-time variants, each on US06 and HWFET, the learned policy used more energy than the rules in 14 of 14 runs (host-simulated), meeting the sensitivity criterion. With the drag coefficient fixed at the published 0.29 instead of the fitted 0.2202, a model that fits slightly worse and fails G2 on two trips, it still used more energy in all 21 sensitivity runs (Section @sec:s-refit). At 0, 5 and 25 °C, each with the seven plant variants on US06, HWFET and UDDS, it used more energy in all 63 runs, by 0.11% to 2.46% (host-simulated). The 25 °C runs carry no cooling load. Fig. @fig:sensitivity shows all 98 runs, one point each, with the plant variant in the rows; no point falls at or below zero.

![fig:sensitivity](paper/figures/fig-sensitivity.png){width=col place=h}
Caption: Learned minus rule-based energy (%) in each plant variant, for the five sets of sensitivity runs (host-simulated).

The audit and the trip validation answer different questions, verification of the code and validation against data [@oberkampf2010; @sargent2013], and the mutants show that neither covers the other. Here the trip pass was read as if it covered the code paths that only a controller exercises, and a learned controller searches for exactly those paths.
