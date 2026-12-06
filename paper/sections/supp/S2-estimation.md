# SPEED ESTIMATION AND SENSOR-FAULT DETECTION {#sec:s-estimation}

This section gives the full speed-loop results summarised in Section @sec:estimation. The one energy gain found in the study sits in the speed loop, a level below the energy manager of Section @sec:ems. Results are PIL-evaluated when the code ran on the ESP32-S3 in the processor-in-the-loop (PIL) arrangement, with computation times target-measured, and host-simulated when they ran on the host only. Faults were injected in software, and no physical accelerometer was used. The detector and fallback are evaluated as monitoring functions only; no ISO 26262 or safety-of-the-intended-functionality claim is made.

## Where the Noise Loss Sits

Sensor noise raises the energy used under the rule-based manager. On US06 the energy, on the comparable scale of Section @sec:controllers, rose from 190.98 Wh/km at the noise floor to 200.42 Wh/km at ten times the floor (PIL-evaluated). The speed loop turns the reading into a torque command at 100 Hz, so noise becomes alternating drive and brake commands. Either the manager decides worse on a noisy state, or the loop wastes energy on the reversals.

Simulation supports the second reading: with the manager fixed, replacing only the speed estimate cut 200.3 to 190.6 Wh/km at ten times the noise and torque reversals from 1,342 to 83 per km (host-simulated, five seeds).

## Two-State Kalman Speed Estimator

The estimator is a Kalman filter [@kalman1960] over the speed $v$ and an unknown acceleration $w$, which absorbs what the vehicle model gets wrong, such as extra mass or headwind. The prediction advances the speed with the road-load model $a_{m}$ and the commanded torque $\tau$. On the target the state acted on is one request old, so the prediction uses the command before last; only the target exposed this.

$$ \hat{v}^{-}_{k} = \hat{v}_{k-1} + \left[ a_{m}(\hat{v}_{k-1}, \tau_{k-j}) + \hat{w}_{k-1} \right] \Delta t, \qquad \hat{w}^{-}_{k} = \hat{w}_{k-1} $$ {#eq:estimation-predict}

Here $j = 1$ in the host loop, $j = 2$ on the target, and $\Delta t$ is 10 ms. The covariance $P$ of the two states is carried forward with the transition matrix of a speed driven by a constant acceleration, and the process noise is diagonal.

$$ P^{-}_{k} = F P_{k-1} F^{\top} + Q, \qquad F = \begin{bmatrix} 1 & \Delta t \\ 0 & 1 \end{bmatrix}, \qquad Q = \begin{bmatrix} q^{2} & 0 \\ 0 & q_{w}^{2} \end{bmatrix} $$ {#eq:estimation-cov}

The process allowances $q = 0.002$ m/s and $q_{w} = 0.02$ m/s² are per step and were set on the first 600 s of the urban training cycle. The measurement $z_{k}$ corrects both states, with a variance $r^{2}$ re-estimated from the jitter of the reading, and the covariance is then updated as $P_{k} = (I - K_{k} H) P^{-}_{k}$ with $H = [1 \; 0]$ and gain $K_{k} = P^{-}_{k} H^{\top} / S_{k}$.

$$ \nu_{k} = z_{k} - \hat{v}^{-}_{k}, \quad S_{k} = P^{-}_{vv} + r^{2}, \quad \hat{v}_{k} = \hat{v}^{-}_{k} + \frac{P^{-}_{vv}}{S_{k}} \nu_{k}, \quad \hat{w}_{k} = \hat{w}^{-}_{k} + \frac{P^{-}_{vw}}{S_{k}} \nu_{k} $$ {#eq:estimation-update}

Two firmware images differing only in this input ran on the target, on three cycles at the noise floor, a second US06 noise seed, and US06 at three and ten times the floor. The baseline acts on the raw reading. Table @tab:estimation-noise gives the result. Table @tab:estimation-noise is PIL-evaluated, with one run per cell.

Table: tab:estimation-noise | Energy and peak battery current for the baseline loop and the two-state estimator. | width=col
| Setting | Baseline, Wh/km | Two-state, Wh/km | Peak current, baseline / two-state, A |
|---|---|---|---|
| UDDS, floor | 168.10 | 168.05 | 118 / 111 |
| HWFET, floor | 153.98 | 153.92 | 97 / 92 |
| US06, floor | 190.79 | 190.61 | 284 / 262 |
| US06, floor, second seed | 190.98 | 190.56 | 295 / 260 |
| US06, 3x noise | 191.27 | 190.67 | 330 / 273 |
| US06, 10x noise | 200.42 | 190.80 | 341 / 288 |

The headline loss is taken against the second US06 floor run. Against it the baseline loop loses 9.44 Wh/km (4.9%) at ten times the noise and the two-state estimator 0.24 Wh/km; against the first floor run the losses are 9.63 and 0.19 Wh/km. The baseline's two floor runs differ by 0.19 Wh/km with only the noise seed changed, so the estimator's residual loss is about the size of run-to-run spread. The peak battery current falls from 341 A to 288 A, the worst control computation grows from 62 to 69 µs of a 10,000 µs period, and no step was late. At the noise floor the arms agree within 0.1% on the three cycles and within 0.22% on the second US06 seed, so no saving is claimed there.

The estimator was then set against a cheaper filter. A first-order low-pass filter on the reading, with its smoothing constant of 0.1 chosen on the training cycles at ten times the floor, ran beside the baseline and the estimator in two further noise blocks, at the floor and at ten times it (PIL-evaluated). Table @tab:estimation-lowpass gives all three arms. The blocks use floor seeds 100 and 200 and ten-times seeds 102 and 202; the loss is the ten-times energy minus the arm's own floor, under the rule-based manager.

Table: tab:estimation-lowpass | Baseline loop, low-pass filter and Kalman estimator on US06 in two noise blocks. | width=col
| Arm | Block | Floor, Wh/km | 10x, Wh/km | Loss, Wh/km | Floor RMSE, m/s |
|---|---|---|---|---|---|
| Baseline | 100 | 191.15 | 200.80 | +9.65 | 0.035 |
| Baseline | 200 | 190.89 | 200.63 | +9.73 | 0.023 |
| Low-pass | 100 | 191.89 | 192.00 | +0.12 | 0.107 |
| Low-pass | 200 | 191.91 | 191.51 | -0.40 | 0.107 |
| Kalman | 100 | 191.14 | 190.78 | -0.36 | 0.035 |
| Kalman | 200 | 191.48 | 191.00 | -0.48 | 0.045 |

Most of the recovery belongs to filtering as such. Against the baseline of the same block the low-pass filter recovered 9.53 and 10.14 Wh/km and the estimator 10.01 and 10.21. The estimator's extra 0.47 and 0.07 Wh/km is of the order of run-to-run spread; the baseline's floor moved 0.26 Wh/km between blocks. The rule fixed beforehand would have credited filtering in general only if the low-pass filter recovered at least as much, so it is formally not met, but the margin does not justify crediting the energy recovery to the Kalman structure. The difference shows at the floor. The low-pass filter's clean energy was 0.38% and 0.53% above the baseline floor, and its clean tracking error was about three times higher, 0.107 against 0.023 to 0.045 m/s. What the estimator adds, on this evidence, is filtering without that clean-condition cost, on US06 and the seeds tested.

Two further questions were put to the host, on US06 under the rule-based manager with five noise seeds per cell (host-simulated). The noise floor is white noise of standard deviation 0.02 m/s on the speed reading. The first question is whether the loss belongs to the tuning of the speed controller. The shipped loop is a proportional-integral-derivative (PID) controller whose derivative term is already low-passed with a 0.05 s time constant, and on the host it lost 9.74 Wh/km at ten times the floor, close to the 9.44 to 9.73 Wh/km measured on the target. Removing the derivative cut the loss to 5.71 Wh/km. Cutting the proportional gain to a third of its shipped 120 N·m per m/s cut it to 1.95 Wh/km, with the floor tracking error unchanged at 0.003 m/s on this cycle. Part of the loss is therefore a tuning choice, and a retuned controller is a cheaper partial remedy than an estimator; its effect on disturbance rejection and on other cycles was not tested.

The second question is whether a better-tuned low-pass filter closes the gap to the estimator. No smoothing constant does both jobs. A heavy filter (0.05 to 0.1) held the loss to 0.20 to 0.32 Wh/km but raised the floor energy by 0.20% to 0.59% and the floor tracking error 30 to 65 times; a light one (0.3 to 0.5) kept the floor but lost 1.26 to 2.75 Wh/km. The Kalman estimator lost 0.10 Wh/km, and 0.03 Wh/km with the lower proportional gain, from floor energies within 0.01 Wh/km of the lowest in the table. Table @tab:estimation-tuning gives every arm.

Table: tab:estimation-tuning | Speed-loop tuning variants and low-pass constants against the Kalman estimator on US06. | width=col
| Arm | Floor, Wh/km | 10x, Wh/km | Loss, Wh/km | Floor RMSE, m/s |
|---|---|---|---|---|
| PID as shipped, raw reading | 190.52 | 200.26 | +9.74 | 0.003 |
| PID, no derivative | 190.50 | 196.21 | +5.71 | 0.003 |
| PID, derivative filter 0.2 s | 190.51 | 197.24 | +6.74 | 0.003 |
| PID, proportional gain 40 | 190.48 | 192.42 | +1.95 | 0.003 |
| Low-pass 0.05 | 191.65 | 191.85 | +0.20 | 0.195 |
| Low-pass 0.1 | 190.91 | 191.23 | +0.32 | 0.092 |
| Low-pass 0.2 | 190.65 | 191.37 | +0.72 | 0.041 |
| Low-pass 0.3 | 190.58 | 191.84 | +1.26 | 0.024 |
| Low-pass 0.5 | 190.53 | 193.27 | +2.75 | 0.011 |
| Kalman | 190.47 | 190.58 | +0.10 | 0.003 |
| Kalman, proportional gain 40 | 190.46 | 190.49 | +0.03 | 0.003 |

One criterion fixed before the run failed: clean tracking on UDDS missed its 0.005 m/s bound by 0.004 m/s, within the 0.011 m/s spread of two baseline floor runs; it stays a failure because the bound was set first.

## Bias-Aware Fault Detector

A first detector compared the speed reading with a speed dead-reckoned from measured acceleration. It caught 160 of 160 named faults with an idealised accelerometer (host-simulated), but on the 70 logged trips the logged acceleration and the acceleration implied by logged speed differ by a slow component of about 0.11 m/s², which left it flagged 99% of the time. The bias-aware detector changes the reference the reading is tested against. The dead-reckoned speed carries a state $b$ for the acceleration-channel error, learned with a 2 s time constant and subtracted before integration. A step test handles abrupt faults: a sensor offset arrives in one sample and channel wander does not, so the mean gap $\bar{g}$ of the last $h = 30$ samples is compared with that of the 30 before.

$$ \left| \bar{g}_{\text{new}} - \bar{g}_{\text{old}} \right| > t_{s} \sqrt{\frac{2 \max(s^{2}, r^{2})}{h}} + \alpha h \Delta t $$ {#eq:estimation-step}

Here $s^{2}$ is the pooled variance of the gap, $t_{s} = 6$, and $\alpha = 0.2$ m/s² allows for a changing channel error. The threshold was tuned on the training cycles only; the cases and criteria were not altered after results were seen.

The simulated cases combine five named faults with six acceleration-channel errors, one of them the slow disagreement replayed from four logged trips per data split, and a vehicle 10% heavier than the model. The detector raised no clean false alarm in 4.5 h on validation (HWFET) or 5.8 h on test (US06) and caught 551 and 533 of 560 named faults within 0.5 s (host-simulated), which misses the criteria fixed for it.

Replayed with settings unchanged on the 70 logged trips at their native 10 Hz, 30.4 h in all (host-simulated), the detector raised 0.99 alarm onsets per hour with standstill alarms set apart, meeting its registered limit numerically, but its flag was up for a trip-weighted 59% of recorded time, which no deployed detector could accept. The trips carry no health labels, so an alarm is false only if the channels were healthy. Interpolated to 100 Hz the logs gave 16.2 onsets per hour, a stress diagnostic rather than a validation at the target rate. The detector is not field-ready.

On the target the host injected the faults and simulated the accelerometer, and the detector ran in C, matched to the Python version on 4,000 samples. Table @tab:estimation-faults gives the result for US06 (PIL-evaluated). Table @tab:estimation-faults covers the bias-aware detector with 24 runs per type over three noise draws.

Table: tab:estimation-faults | Injected faults caught within 0.5 s on the target, by fault type. | width=col
| Fault | Caught | Worst tracking error, m/s |
|---|---|---|
| Stuck | 24 of 24 | 0.62 |
| Dropout | 24 of 24 | 0.65 |
| Offset +0.5 m/s | 24 of 24 | 0.83 |
| Offset -0.5 m/s | 24 of 24 | 0.72 |
| Offset +3.0 m/s | 24 of 24 | 0.66 |
| All | 120 of 120 | 0.83 |

In the first campaign the bias-aware detector caught 40 of 40 faults within 0.32 s; the earlier detector caught 33 of 40 and raised 162 false alarms on one clean cycle. The 120 of 120 is these 40 faults repeated over three noise draws, so it counts software faults on a simulated sensor, not independent events. The flag dropped while the fault persisted in 47 of the 120 runs. The first campaign had one clean hour with no false alarm, which bounds the rate only below about 3 per hour at 95% confidence. Eighteen more clean US06 runs from the test split, 3.0 h in all, half with white and half with wandering acceleration noise on new seeds, ran on the target on 12-06. None raised an alarm or flagged a single step. Pooled, 0 alarms in 4.0 h bound the rate below 0.75 per hour, which meets the criterion. That count depends on the retake rule. The first attempt of one wandering-noise run lost 42 frames while background processes loaded the host, and its flag rose for 0.5 s; the retake on the same seed lost none and raised nothing. With the first attempt kept, 1 alarm in 4.0 h bounds the rate below 1.19 per hour, and the criterion is not shown. Table @tab:supp-gates records both counts. No step was late in either campaign; the worst control computation was 74 µs in the first and 75 µs in the second (target-measured).
