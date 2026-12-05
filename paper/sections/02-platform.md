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

## Real-Time Behaviour

Gate G3 was measured over 59,650 control loops (ten minutes) against the target's clock: every loop landed within 25 µs of its slot and none missed its deadline (target-measured). The frame criterion fails: a dropped frame is a reply that misses the 1 ms window, and five repeats of the shipped image dropped 4 to 16 frames per run, attributed to the host operating system answering late in bursts. Section @sec:s-realtime gives the detail.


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

Within each factor of the first corrected campaign the three levels used seeds 0, 1 and 2, so noise level and seed are confounded there; the later repeats add seed offsets of 100 and 200, giving three independent draws per condition (Section @sec:s-realtime).

Table @tab:platform-ledger counts every energy-comparison run on the target and the reason any run left the analysed set. Anything written twice, in Python and in C, has a parity test; a policy network of the deployed shape matches its NumPy original to 2.12e-06. The host is kept idle during a campaign.

## Criteria Fixed in Advance, and What Was Decided Afterwards

A criterion is written down before the experiment it governs, and a result that misses it is reported as a miss. The five gate criteria were committed on 2026-08-30, before the first gate measurement that day; those for the bias-aware detector were committed with its code, so they did not precede the detector itself.

Table @tab:platform-gates holds the criteria of the main results, with dates in 2026; two are missed and one is met only in part. The five criteria of the supporting results, four of them missed, are in Table @tab:supp-gates. A date before the experiment does not mean that no related data existed: the Data seen column records, from the repository history, whether results bearing on the criterion had been seen when it was written, and Section @sec:s-criteria explains the four criteria written with related data in hand. Those are weaker evidence than criteria fixed blind.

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

Table @tab:platform-revisions lists every rule or revision made after results were seen, and the opening of the sealed test trips. The re-run rule and the delay exclusion are judgement calls; Section @sec:ems repeats the main test without either.
