# DISCUSSION AND LIMITATIONS {#sec:discussion}

## Why the Rules Held

With the speed fixed by the tracking loop, three actuation numbers and cabin heat charged back at the energy it saves, the rules sat within 0.01% to 0.16% of a feasible DP policy on four cycles, so the comparison of Section @sec:ems left little visible room for any controller. The gap is a difference from one evaluated reference and does not certify the largest attainable saving. Against that reference the deployed policy, with one reward design and one hyperparameter set, used more energy in 12 of 12 conditions, and the retraining sweep of Section @sec:sweep shows that tuning narrowed the gap without reversing it: the closest configuration still sat 0.15% to 0.27% above the rules on average. The null result is about this task. It does not show that reinforcement learning in general cannot outperform rules, nor that a policy with authority over speed could not win.

## Where the Headroom Is

Headroom appears once the vehicle may choose its own speed. In a host-simulated study with the driver removed, each standard cycle became a route that kept its distance, stops, speed limits and arrival time within 1%. A DP planner [@bellman1957] with a price on time, run in 10 m steps over the whole route and driven through the full model with the rule-based manager, saved 10.4% against the US06 cycle as driven and 1.2% against HWFET. Held within a corridor of 25 m around the recorded drive, as a surrogate for traffic, the US06 saving fell to 5.1%; at 100 m it was 9.7%. A 300 m receding horizon kept most of the saving (9.5%), and a student network trained on the planner's solutions kept almost none (0.03%). These are planning-model results on an empty road with one run per route, nothing ran on the target, and the planner solves its own energy model, so the figures are a reference for where a learned method could be tested, not a claim about one.

## The Audit as a Procedure

The 8.28% gain was not caught by a gate, and repetition on the target reproduced the fault faithfully. Repeated controller runs and timing checks test the controller and the loop; they do not test whether the model's energy account agrees with its physics. The fault-injection study of Section @sec:fault-injection shows that the audit catches errors of this family where the earlier safeguards did not, and it also shows what the audit needs: scenarios that drive every limit to binding, since three planted faults stayed silent on all standard cycles. The reference-policy trigger was applied once, after the fact and only because the result favoured the learner. FI_DISC

Measurement caught what the host could not: the forecaster's compute estimate of 22.28 ms became 36.46 ms on the target, 64% higher (target-measured).

## What Transfers to Vehicle Hardware

The ESP32-S3 is a general-purpose microcontroller, not an automotive-qualified part. The operation count of a network and its weight memory (19.3 KB for the learned policy, 28,894 B for the timed forecaster graph) do not depend on the vendor; timing does not port. The 25 µs period deviation was measured with the target as clock master against a non-real-time host, with radio stacks present in the Arduino image though never started. Flash and cache behaviour, interrupt load from real peripherals, supply current and the fault-tolerance features of safety-rated parts were not examined.

## Scope of the Safety Claims

The sensor-fault detector and the link-outage handling were evaluated as monitoring functions of a research prototype. No claim of conformance with ISO 26262 or the safety of the intended function is made. The fault model is one speed-sensor channel, injected in software, with a simulated accelerometer. The detector's 120 of 120 applies only to such faults; on 70 logged trips its flag was up for 59% of recorded time, so no field-ready detection is claimed.

## Limitations

The arrangement is processor-in-the-loop, not hardware-in-the-loop, with one board and one vehicle model. The model's rolling coefficient is 2.2 times a published coastdown value for a different car; it fails gate G2 on 1 of 7 validation trips (state-of-charge error 2.45 against 2.00 percentage points); it was validated on winter trips only; and its median trip energy error on the Vehicle Energy Dataset is 13.4% to 16.9%. These threaten absolute Wh/km more than the paired ranking: every Wh/km figure in the paper is computed by this model, under winter-identified parameters, for campaigns run at 12 °C, just above the validated envelope, and could differ from a car's by the 13% to 17% seen on transfer. The one-at-a-time sensitivity sweep of Section @sec:plant found no sign change, but a combined error could still move the result. Heater shedding's comfort cost is not modelled.

The learned policy is one algorithm, SAC, with one reward design; the retraining sweep varied seeds and six settings on the host, and only SWEEP_BOARD_LIMIT on the target. The delay exclusion and the 16-frame re-run threshold were set after results were seen (Table @tab:platform-revisions). The corrected campaign ran three noise seeds per condition; the delay settings and the first campaign ran once. US06 was held out of training, but it drove the earlier campaign and its fix; the learned tracking deficit appears there (0.17 to 0.50 m/s) and not on UDDS or HWFET (0.004 and 0.016 m/s). Gate G3 fails its zero-dropped-frame criterion, although dropped frames and the energy difference are unrelated (r = -0.03), and the Kalman estimator was compared with the raw-reading loop and one low-pass filter in two noise blocks, while the planner is simulated only.

A learned speed planner set against the classical solver would test the one place where headroom exists, and a physical accelerometer would replace the simulated drift, so that a detector retuned on logged channels could be tested against it. Sensitivity runs on the board, with noise and more policy seeds, would test the ranking under campaign conditions.

# CONCLUSION {#sec:conclusion}

A Soft Actor-Critic controller initially appeared to reduce model-computed energy use by 8.28% against a rule-based manager in a processor-in-the-loop evaluation on an ESP32-S3. The advantage came from a plant implementation that capped billed battery power without limiting delivered torque. A controller-free sweep exposed it, and the gain is withdrawn.

After the model was corrected and the policy retrained, the evaluated SAC design used more energy than the rules in all 12 distinct conditions, each averaged over three paired noise draws (median 0.50%, Wilcoxon p = 0.0005). A sweep of 23 retrained policies over seeds and six hyperparameter variants narrowed the gap without reversing it. With speed fixed by the tracking loop, the rules sat within 0.01% to 0.16% of a feasible DP policy. The result holds for one vehicle model and one board; absolute Wh/km figures belong to that model.

The transferable result is the audit: limits that act on motion, controller-free sweeps of every command, invariance under limits that do not bind, and a reference-policy trigger applied in both directions. FI_CONC In the speed loop, filtering the reading recovered the energy lost at ten times the sensor noise. Free speed offers 5% to 10% in simulation, and that is where a learned method would next be worth testing.
