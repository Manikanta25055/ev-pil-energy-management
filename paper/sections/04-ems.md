# ENERGY MANAGEMENT AFTER THE CORRECTION {#sec:ems}

This section compares a hand-written energy manager with a learned one on the corrected vehicle model of Section @sec:plant. Both run on the microcontroller. The question is narrow. With the speed profile fixed by a tracking loop and only three actuation numbers to choose, did the evaluated learned policy use less energy than the rules on the corrected vehicle model? It did not.

## Control Structure and the Rule-Based Manager

Two loops share the vehicle. An inner speed loop runs at 100 Hz on the microcontroller and turns the speed reference into motor torque. A slower supervisory energy manager runs at 10 Hz and sends three numbers: the fraction of braking energy routed to the machine (regeneration blend), a ceiling on battery discharge power, and the fraction of the auxiliary load, mainly cabin heating, to shed. The energy manager cannot change the speed reference, so no controller can save energy by driving slower.

The rule-based energy manager is a pure function of state of charge (SOC) and speed, with no memory. Regeneration is full below SOC 0.85, tapers linearly to zero at 0.94, and fades out below 2 m/s so that stops stay predictable. The discharge ceiling is 125 kW above SOC 0.20 and falls linearly to 40 kW at SOC 0.07. Auxiliary shedding stays at zero above SOC 0.15 and rises to a cap of 30% as the pack empties. Two of these constants copy plant limits (0.94 is the battery's maximum SOC and 0.07 its minimum); the others were set by engineering judgement and not tuned against any test cycle. Table @tab:ems-hyper lists them next to the learned policy's settings.

## Headroom Under a Fixed Speed Profile

An approximate feasible-policy reference was computed by dynamic programming (DP) [@bellman1957] on the WLTC class 3b cycle and the three dynamometer schedules UDDS, HWFET and US06 [@epacycles], at a starting SOC of 0.80 and 12 degrees C. The DP carries SOC as its only state, takes the slow branch of the battery model from a nominal forward run, and holds the discharge ceiling at the motor maximum, so its value function is approximate; the reference figure comes from running the derived policy through the full vehicle model. It is a feasible policy, not a certified optimum of the physical plant. The rule-based manager differs from the energy of this reference policy by 0.01% to 0.16%: 153.90 against 153.89 Wh/km on the highway cycle (HWFET), 167.93 against 167.67 on the urban cycle (UDDS), 190.47 against 190.39 on the aggressive cycle (US06) and 175.99 against 175.94 on WLTC class 3b (host-simulated). The reference policy is a constant instruction: recover as much braking energy as the pack accepts. The DP was run again on the corrected model and the gaps did not change, because its ceiling never binds. Re-solving it on SOC grids of 81 to 321 points and action sets of 6 to 77 combinations left the reference energy unchanged to three decimals on all four cycles (host-simulated), since every grid gave the same constant instruction. That check covers the grid only. Under the specified model and objective, the gap does not certify the largest saving physically attainable: the single SOC state, the exogenous slow branch and the fixed ceiling remain approximations.

The small gap follows from the structure. Acceleration depends on torque and grade alone, so regeneration blend and shedding cannot alter the speed trajectory, and a ceiling can only remove power the speed loop needs, which the tracking constraint forbids. Shedding is priced at the energy it saves, which makes it neutral. Against this reference a learned policy had little visible room, and the experiment cannot tell a good learner from a poor one by energy alone. A gain needs a task with headroom; Section @sec:discussion notes where one exists.

## The Learned Policy

The learned policy is trained with Soft Actor-Critic (SAC) [@haarnoja2018]. It observes eight scaled quantities: SOC, speed, acceleration, battery temperature, road grade, tracking error, and the mean and maximum of the next 3 s of reference-implied traction power. It outputs the same three numbers as the rules, mapped affinely from $[-1, 1]$ to the physical ranges. The reward is the negative sum of battery energy, shed auxiliary energy at the price it saves, a tracking-error term and penalties for excess current and low SOC; Table @tab:ems-hyper gives the weights. The deployed actor is 8-64-64-3 with 4,931 parameters. Training used the WLTC3B and UDDS cycles with the HWFET cycle for validation, five seeds of 200,000 steps each.

The campaign below used one hyperparameter set; Section @sec:sweep reports a later sweep over seeds and settings.

Table: tab:ems-hyper | Settings of the learned policy and the rule-based manager. Library values are defaults of the Stable-Baselines3 SAC class; the others are set in the training script. | width=page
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

The comparable energy scale charges shed cabin heat back at exactly the energy it saved, so a policy that switches the heater off cannot look efficient. All ranking uses it.

After the model correction, five seeds per arm were retrained and scored on HWFET (host-simulated). The arm without forecast channels reaches 154.86 +- 0.51 Wh/km (seed standard deviation) against 153.90 for the rules, and the arm with them reaches 155.12 +- 0.82. The no-forecast seed with the lowest validation energy, seed 3 at 154.21 Wh/km, was exported to the target. It costs 0.121 ms per decision on average and 19.3 KB on the ESP32-S3 [@esp32s3], and its outputs match the host implementation to 2e-06 against a tolerance of 2e-05 (target-measured, on another seed of the same network). Everything below concerns this one deployed seed. The worst policy computation in the campaign loop took 0.84 ms.

## Forecast Ablation

The forecast ablation removes two observation channels, the mean and maximum of the next 3 s of reference-implied traction power, which are computed from the reference speed. It is not the Transformer forecaster of Section @sec:forecast, which never ran inside the energy-management loop. Seeds are paired. On the original vehicle model the difference (with minus without) is +0.240 Wh/km with a 95% bootstrap interval of -0.669 to +1.228; after retraining on the corrected model it is +0.262 with an interval of -0.698 to +0.982 (both host-simulated, five paired seeds). Both intervals contain zero. No equivalence margin was set, so the result is the absence of a detected effect and not proof of none. Under a fixed speed profile the best action does not depend on what happens next, which agrees with the DP result. The deployed policy was trained without them.

## Corrected Campaign on the Target

The campaign closes the loop in the processor-in-the-loop (PIL) arrangement: the speed loop runs on the microcontroller at 100 Hz and the energy manager at 10 Hz, and the host simulates the vehicle, motor, inverter and battery. An arm is one controller under test; a setting is one combination of conditions. Six factors were each swept across three levels, one at a time from a US06 baseline at 12 degrees C: driving cycle (UDDS, HWFET, US06), road grade (+0.03, 0 and -0.03 rad), starting SOC (0.85, 0.55, 0.25), sensor noise (1x, 3x and 10x a stated floor), communication delay (none, 10 ms, 30 ms) and driver aggression (a time scaling of the reference by 1.0, 1.25 and 1.5). Each setting ran once per arm: 36 runs, 32 of them in the valid set, and 2,282,832 control steps, none late against the loop's own deadline (step timing target-measured; energy and tracking PIL-evaluated).

The two delay settings above zero are excluded because the host cannot answer within the delay and neither controller follows the cycle (tracking error 25.7 to 43.4 m/s); the exclusion rule, a tracking error of 1 m/s or more, was fixed after those runs were seen, and the largest valid error is 0.504 m/s. The remaining 16 settings are not 16 distinct conditions. Five of them are the same nominal US06 condition (mixed driving, no delay, flat road, 1x noise, driver 1.0), reached through different axes; the SOC 0.55 setting starts at a different charge and is not one. The valid set therefore holds 12 distinct conditions. Three of the five repeats used noise seed 0, so they differ mainly in link timing and run order, which is why their spread is a floor on run-to-run variation and not a full estimate of it. The repeats below give that estimate.

The rule arm used 190.73 to 191.41 Wh/km across the five repeats, a range of 0.36%, and the learned arm 191.43 to 191.98, 0.29%. The learned policy used less energy in 1 of the 16 settings, uphill at -0.02%, a difference smaller than that spread, and 0.94% more on average (median +0.35%). Counting each distinct condition once, with the five repeats merged into their mean, it was higher in 11 of 12 (median +0.31%, exact Wilcoxon p = 0.001). Downhill (+5.71%) and 10x sensor noise (+4.45%) carry the mean. The difference in dropped frames between the arms is unrelated to the energy difference (r = -0.03 over the 16 settings).

On tracking, the learned policy has a root-mean-square error (RMSE) of 0.17 to 0.24 m/s on most US06-based settings, 0.33 m/s at driver aggression 1.25 and 0.504 m/s at 1.5, against 0.010 to 0.098 m/s for the rules. On UDDS and HWFET it stays at 0.016 and 0.004 m/s.

## Repeats With New Noise Draws

Each of the 12 conditions then ran twice more per arm, with noise seeds offset by 100 and 200, the same build and re-run rule, and a test fixed before the runs (PIL-evaluated). The statistical unit is the condition. For each condition and draw the paired difference is 100(learned/rules - 1) on the comparable scale; the three draws are averaged, and the test runs over the 12 condition means. Same-seed runs of the first campaign do not enter as extra samples. The rule arm reproduced its first campaign within 0.57% (median 0.15%). Averaged over the three seeds, the learned policy used more energy in 12 of 12 conditions and in 35 of 36 paired runs, by a median of 0.50% (bootstrap 95% interval 0.30% to 0.82%). The exact two-sided Wilcoxon test over the 12 conditions gives p = 0.0005, meeting the criterion; the verdict stands (Table @tab:ems-repeats). The learned arm also dropped more frames: 8 of its 24 new runs exceeded 16 and were retaken, against 4 for the rules; two retakes, at 23 and 55, stand under the rule. The run records, the analysis script and a ledger of every attempt are in the public repository, and one command regenerates the table and the test (Data and Code Availability).

Table: tab:ems-repeats | Corrected campaign with three noise seeds per condition, comparable energy scale. Means of three seeds per arm; range is (max - min)/min of the learned arm; Nominal is the Mixed setting. PIL-evaluated. | width=page
| Condition | Rules (Wh/km) | Learned (Wh/km) | Difference (%) | Learned range (%) |
|---|---|---|---|---|
| Urban | 168.16 | 169.29 | +0.67 | 0.23 |
| Highway | 153.96 | 154.43 | +0.30 | 0.05 |
| Nominal | 191.02 | 191.58 | +0.29 | 0.14 |
| Uphill 0.03 rad | 305.05 | 305.31 | +0.09 | 0.09 |
| Downhill 0.03 rad | 79.45 | 84.55 | +6.42 | 1.65 |
| SOC 0.85 | 190.90 | 192.04 | +0.59 | 0.90 |
| SOC 0.55 | 191.02 | 191.82 | +0.42 | 0.50 |
| SOC 0.25 | 190.98 | 191.48 | +0.26 | 0.41 |
| Noise 3x | 191.68 | 193.55 | +0.97 | 0.80 |
| Noise 10x | 201.04 | 210.41 | +4.66 | 0.42 |
| Driver 1.25 | 196.96 | 197.79 | +0.42 | 0.54 |
| Driver 1.5 | 203.91 | 205.09 | +0.58 | 0.51 |

## Was the Policy Badly Tuned? {#sec:sweep}

A null result for one hyperparameter set invites the reply that the learner was badly tuned. The deployed configuration was therefore retrained in a sweep on the corrected model (host-simulated): the original settings over five seeds, and six variants over three seeds each, namely three times the training budget (600,000 steps), a learning rate of 1e-4, a discount of 0.9, a fixed entropy coefficient of 0.01, a 256-256 hidden network, and twice the reward weight on shed cabin heat. Each of the 23 policies was scored against the rules on WLTC class 3b, UDDS, HWFET and US06 on the comparable scale (Fig. @fig:sac-sweep).

![fig:sac-sweep](paper/figures/fig-sac-sweep.png){width=col}
Caption: Learned minus rule-based energy for 23 retrained policies, by configuration, on four cycles; each point is one seed. Positive means the learned policy used more. Host-simulated, corrected model.

Of 92 cycle scores, 90 were above the rules, with a median of +1.71%. The two below were a seed with discount 0.9 on UDDS, by 0.02%, and another on US06, by 0.07% at a tracking error of 0.504 m/s, against 0.0013 m/s for the rules. Both are smaller than the 0.36% spread of the rule arm across repeats on the target. The discount of 0.9 came closest on every cycle (mean +0.15% to +0.27%); why was not examined. More training, a lower learning rate, a fixed entropy and a heavier price on comfort each moved the gap by less than the spread between seeds, and the wider network, about 69,000 parameters, was worse on every cycle. Under the selection rule of the deployed policy, lowest HWFET gap with US06 unseen, the pick is the discount-0.9 policy of seed 11 (+0.02% on HWFET). BOARD_RESULT Better tuning narrowed the gap to the rules without reversing it, as a headroom of 0.16% at most would predict.


When the host link drops, the firmware falls back to the rule-based action inside the speed loop after 300 ms and ramps torque to zero after 50 ms without vehicle state. Swept over outages of 0.2 to 10 s on US06 (PIL-evaluated), this handling gave a larger worst speed error than holding the last command up to 4 s (6.67 against 3.73 m/s at 4 s) and a smaller one from 5 s (7.40 against 7.97 m/s; 13.3 against 18.2 m/s at 10 s). It is a behaviour with a stated cost, not a safety measure.
