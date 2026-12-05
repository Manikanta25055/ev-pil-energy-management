# EXPERIMENTAL PLATFORM AND METHOD {#sec:platform}

Every result in the paper carries one of three labels. Target-measured means a quantity of the processor itself, recorded while the code ran on the microcontroller: loop timing, computation time, counters and memory. PIL-evaluated means a vehicle outcome, such as energy in Wh/km, tracking error, battery current or a fault caught, that the host model computed while the controller ran on the target; it is a model figure, and no battery or vehicle was metered. Host-simulated means the host alone ran the controller and the model. Table @tab:platform-gates lists every criterion fixed in advance with its outcome, and Table @tab:platform-revisions every rule or revision made after results were seen.

## Processor-in-the-Loop Arrangement

The arrangement is processor-in-the-loop (PIL), not hardware-in-the-loop. The processor is real: an ESP32-S3 runs the control firmware, receives its inputs over a serial link and must answer before a wall-clock deadline [@esp32s3]. A host laptop simulates the vehicle, motor, inverter, battery, driver and sensors. Faults are injected in software. The part is a general-purpose microcontroller, not an automotive-qualified one (Section @sec:discussion).

In each 10 ms period (Fig. @fig:platform-architecture) the target, as clock master, sends a step request. The host adds seeded sensor noise to the plant state and replies with a frame of 11 floating-point values. The target returns four: torque, regeneration blend, power limit and auxiliary derate. The host steps the model and logs the result.

The firmware can block inside the slot until the reply arrives (synchronous mode) or act on the latest state already held and read replies for at most 1 ms (pipelined mode). The pipelined mode is the one reported here. The controller therefore acts on a measurement 10 ms old. The forecaster shown on the target side was benchmarked there but is not part of the shipped image.

![fig:platform-architecture](paper/figures/fig-platform-architecture.png){width=page}
Caption: Processor-in-the-loop arrangement, with the simulated host on the left and the real target on the right.

## Target Hardware and Firmware

The target has two Xtensa LX7 cores at 240 MHz and 8 MB of pseudo-static random-access memory (PSRAM), and its FreeRTOS firmware runs four tasks. The 100 Hz speed loop has core 0 and the highest priority; it is a different task from the energy manager. It combines a proportional-integral-derivative (PID) controller with a physics feedforward and, in some builds, a speed estimator and fault detector. Core 1 hosts the energy manager and an inference task at 10 Hz and a diagnostic task at 2 Hz, so inference cannot delay control.

Which energy manager runs is a compile-time choice: the firmware builds the learned policy when its generated weight header exists and the rule-based manager otherwise. A campaign therefore needs one image per controller, and a diagnostic counter of policy steps, which cannot be non-zero in the rule-based image, confirms the choice.

The firmware moved from the vendor framework to the Arduino core, which yields a different binary from the same source, so every gate was measured again: the forecaster took 35.03 ms instead of 36.46 ms and the policy 0.123 ms instead of 0.121 ms. The Arduino image carries radio stacks that nothing starts. The board's supply current was not measured in this study, so no result concerns the power drawn by the microcontroller itself.

## Real-Time Behaviour

Gate G3 was measured over 59,650 control loops, ten minutes, against the target's own clock. On the first Arduino-core run every loop landed within 25 µs of its slot, the worst control computation took 61 µs and no loop missed its deadline.

The frame criterion fails. A dropped frame is a reply that misses the 1 ms window. The first run had 9. All 121,208 frames arrived intact; the record attributes the misses to the host operating system answering late in bursts. Torque is ramped down only after more than five consecutive stale steps. That happened once.

Five repeats of the shipped image gave 16, 4, 6, 9 and 9 dropped frames, or 8.8 per run with a Poisson 95% interval of 6.4 to 11.8; the events cluster, so the true interval is wider. Late control steps were 0 in every run, and the criterion was not loosened.

## Terms and Repetition

Table @tab:platform-terms defines the terms the paper uses for its experiments. The campaign sweeps six factors one at a time from a US06 baseline, at three levels each, for 36 runs across two arms. The two nonzero communication-delay settings, four runs, were excluded afterwards (Table @tab:platform-revisions), leaving 32 runs in 16 valid settings. Five of the 16 are the same nominal US06 condition reached from different factors, so the valid set holds 12 distinct conditions. Sensor noise is Gaussian; at the floor its standard deviation is 0.02 m/s on the speed reading and 0.05 m/s² on acceleration, so ten times the floor is 0.2 m/s on speed.

Table: tab:platform-terms | Terms used for the experiments. | width=col
| Term | Meaning |
|---|---|
| Arm | One controller under test (rule-based or learned energy manager; baseline loop, low-pass filter or Kalman estimator) |
| Setting, cell | One factor at one level, run once per arm in a campaign |
| Condition | A distinct physical scenario; several settings can be the same condition |
| Draw | One noise realisation, set by a seed; draws 0, 100 and 200 are paired across arms |
| Block | The runs of the estimator study that share one pair of noise seeds |
| Campaign | One pass over all cells on the target with one firmware image per arm |
| Retake | A run repeated because the first attempt exceeded 16 dropped frames |
| Comparable scale | Battery energy plus shed cabin heat charged back at the energy it saved, in Wh/km |

In the first corrected campaign seed 0, 1 or 2 is paired with the three levels of each factor, so within a factor the noise level is confounded with the seed, and since the plant and both controllers are deterministic, a repeat with the same seed replays the same noise. The later repeats add seed offsets of 100 and 200, giving three independent draws per condition.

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

Anything written twice, in Python and in C, has a parity test; a policy network of the deployed shape matches its NumPy original to 2.12e-06. The host is kept idle during a campaign.

## Criteria Fixed in Advance, and What Was Decided Afterwards

A criterion is written down before the experiment it governs. A result that misses it is reported as a miss. The five gate criteria were committed on 2026-08-30 with the design specification, before the commit that records the first gate measurement later that day. The criteria for the speed estimator and the first fault detector were committed on 2026-10-06, before any arm was run. Those for the bias-aware detector were committed on 2026-10-08 in the same commit as its code, so they did not precede the detector itself, whose step threshold was tuned on training data only. The 2026-10-14 measurement round was planned and committed before its runs.

Table @tab:platform-gates holds every such criterion in the paper, with dates in 2026; six are missed and one is met only in part. A date before the experiment does not mean that no related data existed. The Data seen column records, from the repository history, whether results bearing on the criterion had been seen when it was written. Three later criteria were written with related data in hand. The headroom gaps of the rules on the earlier model were known from week 7, and the rules' ceiling never bound, so the corrected gaps were expected to match. The three-draw test pools the seed-0 draw, which had already shown 11 of 12. The low-pass rule was written after the Kalman estimator had run on the target. For G2, Part A's 50% torque bound was committed in the same commit as the per-trip torque results, including the worst case of 48.6%, and the record does not show that the bound came first (Table @tab:platform-revisions). These criteria are therefore weaker evidence than those fixed blind, and the Data seen column says so.

The comparison of the two energy managers had no outcome criterion; its acceptance rule, dated 2026-09-21, required only that the 36 runs be recorded, and no later record adds one, so the comparison is descriptive (Section @sec:ems). A ridge regression passed G4 before any proposed forecaster existed. In Table @tab:platform-gates, H marks a host-simulated outcome, P a PIL-evaluated one and T a target-measured one.

Table: tab:platform-gates | Criteria fixed in advance, with the date of each record, whether related data had been seen, and the outcome. | width=page
| Id | Criterion fixed in advance | Fixed | Data seen | Outcome |
|---|---|---|---|---|
| G1 | 0.1 M multiply-accumulates in 20 ms or less | 08-30 | No | Pass: 3.30 ms (T) |
| G2 | Power RMSE within 10% of mean; final SOC within 2 points | 08-30 | Part A bound: yes | Validation: fail on 1 of 7 trips, SOC 2.45 (H). Test, opened 12-05: pass on 7 of 7 (H) |
| G3 | Period jitter at the 99th percentile 1 ms or less; zero dropped frames in 10 min | 08-30 | No | Jitter pass, 25 µs; frames fail, 4 to 16 per run (T) |
| G4 | RMSE at 3 s 10% below persistence | 08-30 | No | Pass: 14.5% for the weakest model (H) |
| G5 | 40 ms or less; model plus arena 300 KB or less | 08-30 | No | Partial: 36.46 ms and 28,894 B pass; converted model not run on target (T) |
| Ablations | Null result accepted for physics loss and forecast inputs | 08-30 | No | Both null (H) |
| Headroom | Rules within 0.5% of the DP reference, corrected plant | 10-14 | Yes, earlier model | Met: 0.01% to 0.16% (H); the same gaps hold against the lower bound of Section @sec:ems (H) |
| Sensitivity | Sign of learned minus rules unchanged in every plant variant | 10-14 | Nominal model only | Met: learned worse in 14 of 14 runs (H) |
| Three draws | Learned higher if exact Wilcoxon p < 0.05 over 12 conditions | 10-14 | Yes, seed-0 draw | Met: 12 of 12, p = 0.0005 (P) |
| Estimator | Clean energy within 0.2%; clean tracking within 0.005 m/s; half of 10x loss recovered; tracking below 0.1 m/s | 10-06 | No | Pass, fail (0.0193 against 0.0104 m/s on UDDS), pass, pass (P) |
| Low-pass | Credit filtering in general if low-pass recovers at least as much as Kalman | 10-14 | Kalman arm only | Not met by 0.47 and 0.07 Wh/km, within run spread (P) |
| Detector 1 | No false alarm on a healthy sensor | 10-06 | No | Fail: 1 in 1.26 h with white acceleration noise (P); 162 in one clean cycle with a wandering channel (P) |
| Detector 2 | Every named fault within 0.5 s; under 1 false alarm per clean hour | 10-08 | Training data | Host not met, 551 and 533 of 560 (H); target faults 120 of 120 (P); false alarms not demonstrated: 0 in 1 clean hour bounds the rate below about 3 per hour (P) |
| Detector 2, logs | Same alarm limit on 70 logged trips | 10-14 | First detector only | 10 Hz met, 0.99 per hour, flag up 59%; 100 Hz interpolated fail, 16.2 per hour (H) |

Table @tab:platform-revisions records each rule or revision made after results were seen, and the opening of the sealed test trips. The re-run rule and the delay exclusion are judgement calls; Section @sec:ems repeats the main test without either. The origin of the 16-frame threshold is not recorded; it equals the largest count among the five G3 repeats, but the record does not say it came from them.

Table: tab:platform-revisions | Rules and revisions made after results were seen. | width=page
| Change | Recorded | Prompt | Effect |
|---|---|---|---|
| G2 split into three parts | 08-30 | Pooled form failed all 7 trips | Thresholds kept; torque bound of 50% added in the commit that holds the torque results (worst 48.6%); 1 of 7 fails |
| Delay settings excluded | 09-21 | Neither arm followed the cycle (25.7 to 43.4 m/s) | Rule: tracking error 1 m/s or more; 4 of 36 runs dropped |
| Re-run above 16 dropped frames | 10-07 | Four rule cells run beside other jobs | 17 energy and 8 fault runs retaken (Table @tab:platform-ledger) |
| Deployed policy seed | 10-06 | Five retrained seeds | Lowest HWFET energy, seed 3; US06 not used |
| Plant fix and added checks | 10-06 | Anomalies in campaign tables | 8.28% gain withdrawn; audit of Section @sec:checks added |
| Second fault detector | 10-08 | Logged acceleration did not match the first detector's assumption | Offset state added; criteria recorded with it |
| Retraining sweep and fault injection | 12-04 | Review: was the policy badly tuned; does the audit catch faults | Sections @sec:checks and @sec:ems; no criterion, descriptive |
| Second review round | 12-05 | Review: open the test trips; automatic mutants; reanalysis without retakes; equivalence test; refits | Test trips opened once; all results reported (Sections @sec:plant to @sec:estimation and the supplementary material); no criterion, descriptive |
