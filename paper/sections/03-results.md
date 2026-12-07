# RESULTS {#sec:results}

## The Apparent Learned Gain {#sec:artefact}

The first PIL campaign ran both energy managers on the target over the 36 runs of Section @sec:design, 32 of them valid. The SAC policy used less energy than the rule-based manager in 14 of 16 valid settings, by 8.28% on average and by up to 21.6% at driver aggression 1.5, on the comparable scale (PIL-evaluated). Fig. @fig:plant-reversal shows each setting; a negative value means the learned policy used less energy, and five of the 16 settings repeat the nominal US06 condition.

![fig:plant-reversal](paper/figures/fig-plant-reversal.png){width=col}
Caption: Learned minus rule-based energy (%) per setting, in the earlier campaign on the faulty model and in the corrected campaign.

The gain rose with demand, from 7.57% to 21.61% across driver aggression and from 4.79% downhill to 10.14% uphill, and it was absent on the two gentlest cycles, UDDS and HWFET. A repeat campaign the next day, on firmware that also logged the discharge ceiling, reproduced it at 14 of 16 settings and 8.29% (PIL-evaluated). The ceiling averaged 72.0 kW for the learned policy and 123.4 kW for the rules. A repeat shows that a result is reproducible on a model, not that the model bills fairly.

The gates did not flag the gain. Three cues in the campaign tables did. The learned policy finished 7% below the DP reference of 190.39 Wh/km at equal tracking (0.012 m/s against 0.016 m/s for the rules on US06), a feasible policy the rules matched within 0.04%; its advantage grew with demand; and it vanished on UDDS and HWFET, where demand stays under the 40 kW floor of the ceiling range. Two explanations recorded on the way, peak-current shaving and power limiting by the learned policy alone, were both wrong; a sweep with no controller in the loop settled it.

## The Mechanism and the Correction {#sec:mechanism}

The model applied the discharge ceiling to the bill and not to the motion.

$$ P_{b} = \min(P_{m} + P_{a},\, P_{lim}), \qquad a = f(T_{req}) $$ {#eq:plant-limit}

Here $P_{m}$ is the machine power, $P_{a}$ the auxiliary load and $T_{req}$ the torque requested before any cap. The battery was charged $P_{b}$ while acceleration came from $T_{req}$, so billed and delivered power parted wherever demand exceeded the ceiling. A controller that lowered the ceiling was charged less and still received the motion it asked for. Gate G2 could not have caught this: it replays logged torque, and a replay never asks the model to enforce a ceiling.

A constant ceiling held over US06 on the model before the fix, read from the repository history, isolates the cause (Fig. @fig:plant-correction, host-simulated). A 5 kW ceiling drove all 12.888 km at 8.05 Wh/km, with the same 0.0013 m/s tracking error as an open ceiling at 190.39 Wh/km. A constant 40 kW ceiling billed 174.85 Wh/km. The deployed learned policy, simulated on that model, scored 176.71 Wh/km against 176.53 measured on the target.

![fig:plant-correction](paper/figures/fig-plant-correction.png){width=col}
Caption: Billed energy and distance driven under a constant battery power ceiling on US06, before and after the fix.

The fix gives the motor the power the pack delivered less the auxiliary load, reduces torque to match, and computes acceleration from the reduced torque. Serving the auxiliary load before traction when a limit binds is a modelling choice, not a property of the i3, and it matters only when the ceiling binds, which the rules and the DP reference never make it do. On the corrected model a 5 kW ceiling gives 156.16 Wh/km over 4.453 km with 16.15 m/s tracking error, and a 40 kW ceiling 189.80 Wh/km against 174.85 before (host-simulated). The rules and the DP reference did not change. The learned policy on US06 moved from 176.71 to 190.71 Wh/km, against 190.47 for the rules, with tracking error 0.48 m/s against 0.0013 m/s. The 8.28% gain is withdrawn.

## Rule-Based Versus Learned Energy Management {#sec:ems}

After the correction both arms were retrained or rebuilt and run again on the target. On HWFET the five retrained seeds without forecast channels reached 154.86 ± 0.51 Wh/km (seed standard deviation) against 153.90 for the rules, and those with the channels 155.12 ± 0.82 (host-simulated). Seed 3 of the arm without the channels, the lowest of that arm at 154.21 Wh/km, was deployed, matching the firmware, which feeds zeros on those inputs; the best seed with the channels reached 154.08. Both the variant and the selection rule were fixed on 2026-09-02, when the first policy was deployed, because no forecaster runs on the device.

The corrected campaign ran 36 runs and 2,282,832 control steps, none late against the loop's deadline (target-measured). The two nonzero delay settings left the valid set, since the host cannot answer within the delay and neither controller follows the cycle (tracking error 25.7 to 43.4 m/s); the largest valid error is 0.504 m/s. The remaining 16 settings hold 12 distinct conditions. On this first draw the learned policy used less energy in 1 of 16 settings, uphill at -0.02%, and was higher in 11 of 12 conditions (median +0.31%, exact Wilcoxon p = 0.001). Within a factor this draw confounds noise level with seed, which the repeats remove (Section @sec:s-realtime).

With three paired draws per condition (Fig. @fig:ems-comparison, Table @tab:ems-repeats), the learned policy used more energy in 12 of 12 conditions and in 35 of 36 paired runs, by a median of 0.50% (bootstrap 95% interval 0.30% to 0.82%; PIL-evaluated). The exact two-sided Wilcoxon p = 0.0005 meets the criterion fixed before the runs. In Fig. @fig:ems-comparison a bar is the mean of three draws and a dot one draw; positive means the learned policy used more energy. Downhill (+6.42%) and ten times the noise floor (+4.66%) are the largest differences. Charged instead with the energy drawn at the open-circuit voltage, which adds the pack's internal loss, the learned policy still used more in 12 of 12 conditions (median +0.49%; Section @sec:s-bound-conditions). In Table @tab:ems-repeats Diff. is the mean of the three per-draw differences of (@eq:paired), and the range is (max - min)/min of each arm over its three draws. Nominal is the US06 setting of the driving-cycle factor; the four other settings that reach the same condition were not repeated.

![fig:ems-comparison](paper/figures/fig-ems-comparison.png){width=col}
Caption: Learned minus rule-based energy (%) in the 12 distinct conditions, over three paired noise draws.

Table: tab:ems-repeats | Corrected campaign over three noise draws per condition, on the comparable energy scale. | width=col
| Condition | Rules, Wh/km | Learned, Wh/km | Diff., % | Range, rules / learned, % |
|---|---|---|---|---|
| UDDS | 168.16 | 169.29 | +0.67 | 0.07 / 0.23 |
| HWFET | 153.96 | 154.43 | +0.30 | 0.01 / 0.05 |
| Nominal (US06) | 191.02 | 191.58 | +0.29 | 0.39 / 0.14 |
| Uphill | 305.05 | 305.31 | +0.09 | 0.12 / 0.09 |
| Downhill | 79.45 | 84.55 | +6.42 | 0.57 / 1.65 |
| SOC 0.85 | 190.90 | 192.04 | +0.59 | 0.19 / 0.90 |
| SOC 0.55 | 191.02 | 191.82 | +0.42 | 0.23 / 0.50 |
| SOC 0.25 | 190.98 | 191.48 | +0.26 | 0.31 / 0.41 |
| Noise 3x | 191.68 | 193.55 | +0.97 | 0.28 / 0.80 |
| Noise 10x | 201.04 | 210.41 | +4.66 | 0.40 / 0.42 |
| Driver 1.25 | 196.96 | 197.79 | +0.42 | 0.67 / 0.54 |
| Driver 1.5 | 203.91 | 205.09 | +0.58 | 0.43 / 0.51 |

The learned policy also tracked the cycle less closely. Its root-mean-square error (RMSE) was 0.17 to 0.24 m/s on most US06-based settings, 0.33 m/s at driver aggression 1.25 and 0.504 m/s at 1.5, against 0.010 to 0.098 m/s for the rules; on UDDS and HWFET it stayed at 0.016 and 0.004 m/s.

The effect is small. It is about the size of the rule arm's own spread across draws (median 0.29%, largest 0.67%; Table @tab:ems-repeats). An exact Wilcoxon TOST does not show the arms equivalent within ±0.5% or ±1%; without the downhill and 10x-noise conditions it shows them within ±1% but not ±0.5% (Section @sec:s-reanalysis). The 12 conditions are one-factor-at-a-time variations around US06, so the inference covers these conditions only, and with n = 12, p = 0.0005 is the smallest value the exact test can return. Table @tab:platform-ledger counts every attempt: of 198 energy-comparison runs on the target, 168 were analysed, 12 left under the delay rule, 17 were retaken for dropped frames and 1 was cut off by a host restart.

## Why the Rules Win: The Headroom {#sec:headroom}

On the corrected model the constant maximum-recovery policy of Section @sec:bound attains the lower bound to within $10^{-12}$% on all four cycles, and the traces of the rule arm and that policy agree bit for bit (host-simulated). The rules sit above the bound by 0.006% on HWFET, 0.03% on WLTC class 3b, 0.04% on US06 and 0.16% on UDDS. These gaps are the exact headroom over the rules for any policy that keeps the same motion. Over the 12 target conditions, three noise draws each, the rules sit 0.006% to 0.16% above the bound, most in urban driving and downhill, where regeneration fades below 2 m/s (host-simulated, Section @sec:s-bound-conditions). In the same runs the SOC taper never acted and the charge limit was never reached. In three conditions the rules' ceiling or the discharge limit each binds on at most 0.3% of steps, so the bound is not strict there, but the rules stay within 0.05% of the maximum-recovery policy. The DP reference found the same constant policy, and grids of 81 to 321 SOC points and 6 to 77 action combinations left it unchanged to three decimals.

A policy outside the class can go below the bound, but only by lowering its ceiling until it binds, and then it pays in tracking. Fig. @fig:headroom prices this on US06 (host-simulated). The line is the controller-free sweep, a constant ceiling held with no controller in the loop: open, it sits on the bound at a tracking error of 0.0013 m/s; at 80 kW it was 0.08% below the rules at 0.011 m/s, and at 40 kW 0.35% below at 0.52 m/s. The squares are the 23 retrained policies of Section @sec:sweep on the same cycle, and the vertical axis is linear within ±1% and logarithmic beyond. Every policy lies above both the bound and the line. The deployed policy shows the same pattern on the target. By the first property of the bound, blend and shedding cannot move the car, so its larger tracking error on US06 settings (0.17 to 0.24 m/s against 0.010 to 0.098 m/s for the rules) means its ceiling bound at times. At that tracking error a constant ceiling saves between 0.08% and 0.35%, yet the policy used more energy than the rules, so it lost through tracking and through errors in its outputs, not by missing a saving the bound allows.

![fig:headroom](paper/figures/fig-headroom.png){width=col}
Caption: Energy against speed tracking error on US06 for a constant power ceiling, the retrained learned policies and the rules (host-simulated).

So the rules win because the task leaves almost nothing to win. With the speed fixed, the blend and the shedding cannot alter the trajectory, recovering every joule the pack accepts is optimal, and the rules already do that whenever the ceiling does not bind. Without giving up tracking, a learned policy can at best match them, and any error in its three outputs costs energy. On US06 a constant ceiling that gives up tracking buys at most a few tenths of a percent. In hindsight the proposition could have been written before any learning campaign; it was not.

## Defending the Result: Was the Learner Badly Tuned? {#sec:sweep}

A loss by one learned policy invites the reply that it was badly tuned. Four tests address this.

First, the retraining sweep of Section @sec:design gave 23 policies and 92 cycle scores on the host, of which 90 were above the rules, with a median of +1.71%. In Fig. @fig:sac-sweep each point is one policy on one cycle, grouped by the setting that was changed, and a positive value means the learned policy used more energy. The two below were a seed with discount 0.9 on UDDS, by 0.02%, and another on US06, by 0.07% at a tracking error of 0.504 m/s. Both are within the rule arm's own spread across noise draws on the target (Section @sec:ems). The discount of 0.9 came closest on every cycle (mean +0.15% to +0.27%). More training, a lower learning rate, a fixed entropy and a heavier price on comfort each moved the gap by less than the spread between seeds, and the wider network, about 69,000 parameters, was worse on every cycle. The policy closest to the rules on HWFET then ran on the target over the 12 conditions. It used more energy in 11 of 12 (median +1.15%, exact Wilcoxon p = 0.002), against +0.65% for the deployed policy on the same draws (PIL-evaluated; Section @sec:s-sweep).

![fig:sac-sweep](paper/figures/fig-sac-sweep.png){width=col}
Caption: Learned minus rule-based energy (%) for the 23 retrained policies on four cycles, grouped by the setting changed (host-simulated).

Second, the tracking weight was halved and doubled, three seeds each. All 24 cycle scores were above the rules, with median gaps of +1.32% and +1.14% against +2.62% for the original settings on the same seeds, and the largest tracking error was 0.079 m/s (host-simulated). Neither weight bought energy with tracking.

Third, removing the two look-ahead channels lowered HWFET energy by 0.262 Wh/km on average after retraining, with a 95% bootstrap interval for the change of -0.982 to +0.698 Wh/km over five paired seeds (host-simulated), so the inputs were not the limit either.

Fourth, the same learner finds headroom when the model offers it. With the original fault planted alone in the corrected model (fault F01 of Section @sec:fault-injection), the policy of the first campaign used 7.22% less than the rules on US06. Five SAC learners were then trained under F01 at the full 200,000 steps. The one with the deployed policy's seed matched that policy's energy to every digit on US06 and HWFET, so it is in effect a replay of the original training, not an independent finding. Of the four other seeds, two went past the 2% trigger of group (iv), at 2.50% and 2.24% below the rules (host-simulated; Section @sec:s-groupiv). At half that budget, the learner used 1.18% less than the rules on US06 under F01 and 1.54% less on HWFET when shed heat was no longer charged back. The learner can exploit a few percent of headroom. On the corrected model there is at most 0.16% to exploit, less than the cost of its own output errors.

Better tuning narrowed the gap without reversing it, as the bound predicts for a policy that tracks as the rules do. The tests do not show that reinforcement learning in general cannot beat rules, nor that a policy with authority over speed could not win.

## Comparison of the Two Controllers {#sec:rule-vs-ai}

Table @tab:rule-vs-ai collects the comparison. The rule-based manager is the better choice for this task on every measured axis; the learned policy's only use here was to expose the model fault, which it found and exploited where the rules never went.

Table: tab:rule-vs-ai | Rule-based and learned energy managers on the same task and target. | width=col
| Property | Rule-based | Learned (SAC) |
|---|---|---|
| Energy, 12 conditions, three draws | Lower in 12 of 12 | Higher by median 0.50% |
| Gap to lower bound, four cycles and 12 conditions | 0.006% to 0.16% | Above the rules in 90 of 92 sweep scores |
| Tracking RMSE, US06 settings | 0.010 to 0.098 m/s | 0.17 to 0.504 m/s |
| Parameters | 11 hand-set constants | 4,931 weights |
| Target cost per decision | Three clipped ramps | 0.84 ms in the loop, 19.3 KB |
| Design effort | None tuned on a test cycle | 5 seeds of 200,000 steps |
| Under the original model fault | Unaffected; ceiling never binds | Apparent 8.28% saving |
| Behaviour | Readable pure function of SOC and speed | Network; needs audit |

Free speed is where headroom appears. In a host-simulated study with the driver removed, a DP planner that kept each cycle's distance, stops, limits and arrival time within 1% saved 10.4% against US06 as driven and 1.2% against HWFET. Held within 25 m of the recorded drive, the US06 saving fell to 5.1% (Section @sec:s-planning). These are planning-model results with nothing run on the target, a reference for where a learned method could next be tested.

## Platform Timing and Supporting Results {#sec:supporting}

Gate G3 was measured over 59,650 control loops (ten minutes) against the target's clock: every loop landed within 25 µs of its slot and none missed its deadline (target-measured). Its frame criterion fails: five repeats of the shipped image dropped 4 to 16 frames per run, attributed to the host operating system answering late in bursts (Section @sec:s-realtime). A policy network of the deployed shape matches its NumPy original to $2.12\times10^{-6}$. Called back to back it takes 0.123 ms per decision (worst 0.128 ms), but in the campaign loop, called once every 100 ms on core 1, every call took 0.835 to 0.836 ms in every run (target-measured). The weights are constant data read from flash through the cache, and the other tasks run between calls, so cache misses are the likely cause; this was not isolated. Neither figure touches the speed loop on core 0, whose worst computation in the campaign was 59 to 68 µs. The policy runs in 32-bit floating point; only the forecaster was quantised. When the host link drops, the firmware falls back to the rule-based action after 300 ms (Section @sec:s-sweep).

Two parts of the study did not feed the energy manager but ran in the same loop on the same target; the supplementary material gives the full account (Sections S1 and S2).

### On-Device Forecasting {#sec:forecast}

A forecaster predicted battery power 3 s ahead from the previous 3.2 s of eight logged signals. Scored once on the seven sealed test trips, a linear regression gained 15.5% over persistence and the best network, a two-layer Transformer, 18.4%, so the linear model kept 84% of the gain for about 1.2% of the compute (host-simulated). On the target the Transformer took 36.46 ms per forecast (35.03 ms on the final firmware build; Section @sec:s-realtime), 64% more than the 22.28 ms predicted from its operation count (target-measured). Gate G5 is met only in part, since the quantised model was not run through an embedded runtime on the target.

### Speed Estimation and Fault Detection {#sec:estimation}

In the speed loop, at ten times the sensor-noise floor the rule-based manager on US06 lost 9.44 Wh/km (4.9%), because the speed controller turned noise into alternating drive and brake commands. A two-state Kalman estimator cut that loss to 0.24 Wh/km on the target (PIL-evaluated). A first-order low-pass filter recovered nearly as much but tripled the clean tracking error, and on the host a speed controller with a third of the proportional gain cut the loss to 1.95 Wh/km without any filter (host-simulated). A bias-aware sensor-fault detector caught 120 of 120 injected faults within 0.5 s on the target and raised no false alarm in 4.0 clean hours (PIL-evaluated). The 4.0 clean hours bound the rate below 0.75 per hour at 95% confidence. That meets its criterion of under one per hour only with the retake rule. One first attempt, with 42 dropped frames, raised an alarm; kept, it gives 1 in 4.0 h and a bound of 1.19 per hour. The flag also dropped while the fault persisted in 47 of the 120 runs, and on 70 logged trips it was up for 59% of recorded time; the detector is not field-ready.
