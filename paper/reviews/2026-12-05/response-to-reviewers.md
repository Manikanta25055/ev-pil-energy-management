# Response to the reviewers, second round (5 December 2026)

Manuscript: "Why Rules Beat a Learned Electric-Vehicle Energy Manager at Fixed Speed: A Processor-in-the-Loop Audit of a Spurious Gain" (earlier titles: "Why Rule-Based Energy Management Outperforms a Learned Policy in an Electric Vehicle: A Processor-in-the-Loop Audit", "A Plant-Model Artefact Behind an 8% Learned Electric-Vehicle Energy Saving: A Processor-in-the-Loop Audit" and "An 8% Learned Energy Saving That Was a Plant-Model Artefact ...").

Each comment is quoted in short form, followed by the response and the place in the revised manuscript. New experiments are labelled as in the paper: (H) host-simulated, (P) PIL-evaluated, (T) target-measured. Scripts and outputs for every new number are in the repository under `scripts/rev_*.py` and `docs/2026-12-05-revision/`. Where a result went against the paper, the claim was changed, not the analysis.

Structure of the revision. After the reviewer comments below were handled, the paper was restructured after further internal review, so that methods, results and validation are separate and the narrative runs from the question of why the rules beat the learned policy to the audit that exposed the fault. The main paper is now: I Introduction; II Related Work; III Methodology (A vehicle model, B energy managers, C processor-in-the-loop platform, D experimental design and statistics, E lower bound under a fixed speed profile, F physical-consistency audit), which reports no results and gives every procedure as an algorithm (Algorithm 1 model validation, gate G2; 2 rule-based manager; 3 SAC training, selection and deployment; 4 the audit; 5 planted faults and mutants) after a methodology flowchart (Fig. 1); IV Results (A the apparent learned gain, B the mechanism and the correction, C rule-based versus learned energy management, D why the rules win: the headroom, E defending the result: was the learner badly tuned?, F comparison of the two controllers, G platform timing and supporting results); V Validation (A criteria fixed in advance, B model against logged trips, C reproducibility on the target, D does the audit catch faults?, E the audit on an open benchmark, F plant fidelity and sensitivity of the ranking); VI Limitations; VII Conclusion. The acknowledgment section has been removed. The former forecasting and estimation sections are Sections S1 and S2 of a separate supplementary document, and Section S3 holds detail tables and longer analyses, which keeps the main paper at 15 pages (17 before this round). Tables in the main paper: 1 terms, 2 corrected campaign, 3 rule-based against learned manager (new), 4 criteria fixed in advance (main results). Tables in the supplement cited below: S6 run ledger, S7 criteria of the supporting results, S8 revisions after results, S9 model parameters, S10 model validity, S11 the audit checks (moved from the main paper), S12 LearningEMS, S13 learned-policy settings; Fig. S1 the retraining sweep. All figures are now embedded as vector graphics.

## Devil's Advocate

**DA-1 (CRITICAL). A feasible DP policy bounds the least energy from above, so it cannot bound headroom.**
Agreed; the argument was wrong as written. Section III-E now states a proposition: for every policy whose discharge ceiling never binds, energy on the comparable scale is at least E_lb = sum of motoring power plus full auxiliary load plus braking power clipped at the regeneration bound. Three properties of the model make this hold; in the third round (below) each is proved from the model's equations in Section S3 ("Proof of the Lower Bound") (identical torque and speed traces for every policy in the class, exact current solve so billed power equals machine plus auxiliary power, shed heat charged back exactly). The constant maximum-regeneration policy is in the class and attains E_lb to within 1e-12 % on all four cycles (H, `scripts/rev_headroom_bound.py`), so it is optimal in the class and the rules' gaps (0.006% HWFET, 0.16% UDDS, 0.04% US06, 0.03% WLTC 3b) are the exact headroom within the class. Policies outside the class (ceiling binds) trade tracking for energy; the controller-free sweep prices that trade (40 kW: 0.35% below the rules at 0.52 m/s tracking error). Section IV-D reports the gaps, the "Headroom" row of Table 4 notes the bound, and Section VII and the abstract use the bound, not the DP reference.

**DA-2 (MAJOR). Abstract says the audit caught all 17; without the probe it caught 14.**
The abstract, introduction and conclusion now give both: 14 of 17 on the standard cycles, 17 of 17 with the synthetic launch-and-stop probe.

**DA-3 (MAJOR). The null result was predetermined; present it as a sanity check.**
Agreed. The comparison is now presented as a question with an answer: Section IV-D, "Why the Rules Win: The Headroom", uses the proposition to show that the task leaves the rules at most 0.16% to gain, so a learned policy can at best match them. Section IV-D also says plainly that the proposition could have been written before any campaign and was not, and Section IV-E tests whether the loss is a tuning failure. The title, abstract and introduction now lead with the comparison and its explanation, with the case and the audit as the route to it.

**DA-4 (MAJOR). Group (iv) was tested with half-budget learners; F01 reached only 1.18%; is the original exploit reproducible?**
Two new tests, reported in Sections IV-E and V-D and the group (iv) row of Table S11, with the detail in Section S3. (a) The originally deployed actor (the one that produced the 8.28%) was replayed on the corrected model with only F01 planted (H, `scripts/rev_f01_original_actor.py`): on US06 it used 176.71 Wh/km against 190.47 for the rules, 7.22% less, at a tracking error of 0.001 m/s, and on the clean model it used 0.13% more. The planted fault reproduces the original exploit, and the 2% trigger would have fired. (b) Five learners were trained under F01 at the full 200,000-step budget (H, `docs/2026-12-05-revision/group-iv/`). On US06 they used 7.22%, 2.50% and 2.24% less than the rules (seeds 3, 4, 0; trigger fires) and 0.48% less and 0.81% more (seeds 1, 2; trigger silent). Seed 3, the seed of the deployed policy, matched the original policy's energy to every digit; the third round (below, NEW-4) treats it as a replay, so the count is two of four independent seeds. The same seed trained on the clean model used 0.36% more than the rules (no false trigger). The paper now says the trigger is only as sensitive as the learner: three of five seeds at full budget, none at half budget.

**DA-5 (MINOR). Better low-pass tuning could close the estimator's advantage.**
Swept on the host (US06, five seeds, `scripts/rev_lowpass_sweep.py`, new tuning table in Section S2, summarised in Section IV-G2). No smoothing constant does both jobs: 0.05 to 0.1 holds the 10x loss at 0.20 to 0.32 Wh/km but costs 0.20% to 0.59% at the floor and 30 to 65 times the clean tracking error; 0.3 to 0.5 keeps the floor but loses 1.26 to 2.75 Wh/km. The Kalman estimator lost 0.10 Wh/km with no floor cost.

**DA alternatives. (a) Evaluation-time action noise; (b) tracking-penalty weight.**
(a) The policy is evaluated with its mean action (deterministic actor), on the host and in firmware; no exploration noise is present at test time. Stated in Sections III-B and IV-E. (b) Six new policies were trained with the tracking weight halved and doubled (three seeds each, H, `docs/2026-12-05-revision/sweep-track/`). All 24 cycle scores were above the rules: median +1.32% at half weight and +1.14% at double weight, against +2.62% for the original settings on the same seeds; the closest scores were +0.16% and +0.14%, both on HWFET; the largest tracking error was 0.079 m/s. Reported in Section IV-E; the board run of the closest sweep policy and Fig. S1 are in Section S3.

**DA alternatives. (c) An analytic look would have shown no headroom.**
Agreed and stated in Section IV-D ("In hindsight the proposition could have been written before any learning campaign; it was not").

**DA. The audit did not catch the artefact; the lesson is standard energy-balance checking.**
Agreed on both counts. Sections III-F and IV-A now say the audit was written after a person noticed the anomaly, and Section V-F places the lesson in simulation verification practice (Oberkampf and Roy 2010; Sargent 2013): validation against logged trips was read as covering code paths that only a controller exercises. What the case adds is that a learner searches exactly those untested paths.

**DA. Missing stakeholders (calibration engineers, benchmark maintainers, functional-safety assessors).**
The users of each check are now named in the conclusion (Section VII): groups (i) and (ii) need no controller and take minutes, so a calibration engineer can run them on each model release and a benchmark maintainer can add them to the benchmark's tests. Section VI keeps the functional-safety scope (no ISO 26262 claim). The separate subsection was folded into these places when the paper was restructured.

## EIC

**W1 (Major). Sections VI and VII dilute the paper; move to supplementary or cut to one paragraph each.**
Both are moved, as the authors decided. The full forecasting and estimation sections, with all their tables and criteria, are now Sections S1 and S2 of a supplementary document with its own reference list. The main paper keeps one paragraph on each in Section IV-G, "Platform Timing and Supporting Results", giving only the main result, its cost and its limit. The introduction and contributions label both as supporting results. With this round's new material the main paper reached 20 pages; after the move, and after detail tables and longer analyses were moved to Section S3, it is 15 pages (17 before this round).

**W2 (Major). Readability; coined terms; one key number per sentence in the introduction.**
A nomenclature table (Table 1, "Terms used for the experiments", Section III-D) defines arm, setting and cell, condition, draw, block, campaign, retake and the comparable scale. The introduction was rewritten: the result paragraphs now carry one key number per sentence, and the speed-loop and sweep numbers moved out of it into their sections.

**W3 (Minor). Title too long.**
Changed first to the reviewer's suggestion, "A Plant-Model Artefact Behind an 8% Learned Electric-Vehicle Energy Saving: A Processor-in-the-Loop Audit". When the paper was restructured the title was changed again, with no number in it, to state the question the paper answers and its scope: "Why Rules Beat a Learned Electric-Vehicle Energy Manager at Fixed Speed: A Processor-in-the-Loop Audit of a Spurious Gain" (18 words). The running head is shortened to match.

**Minor. Footer "VOLUME 11, 2023"; empty DOI line.**
Both came from the IEEE Access class file on the title page. The build now removes the volume line from every page and drops the empty "Digital Object Identifier" line; IEEE sets both at production.

**Minor. Table 2 marks G5 "Pass" but the forecasting section says G5 is not closed.**
Table 4 now reads "Partial: 36.46 ms and 28,894 B pass; converted model not run on target", matching Sections IV-G1 and S1.

## Reviewer 1

**W1 (Major). Some criteria were set after related data existed; add a "data seen" column; was 48.6% known before 50% was chosen?**
Table 4 (main results) and Table S7 (supporting results) have a new "Data seen" column, filled from the repository history. Headroom (US06 gap known in week 7), Three draws (seed-0 draw run first), the G2 Part A torque bound, Low-pass (Kalman arm only), Sensitivity (nominal model only) and both Detector 2 rows are marked; Section S3 explains each. For G2 Part A: the 50% bound and the torque results (worst 48.6%) are in the same commit (207b224, 30 August 2026), and the working note cites a measured noise floor of 27%, so the bound was chosen with the result in view. Table 4 and Section V-B say this.

**W2 (Major). The inference covers only these 12 conditions; p = 0.0005 is the floor for n = 12; the effect is the size of PIL spread. Add TOST and the effect without downhill and 10x noise.**
Summarised in Section IV-C, in full in Section S3 (H on stored PIL runs, `scripts/rev_reanalysis.py`). The text now limits the inference to these 12 one-factor-at-a-time conditions and says that p = 0.0005 is the smallest value the test can give. Exact Wilcoxon TOST (Schuirmann 1987): equivalence within 0.5% is not shown (p = 0.66), nor within 1.0% (p = 0.12). Without downhill and 10x noise: median 0.42%, 10 of 10, p = 0.002; equivalence within 1.0% is then shown (p = 0.001) but not within 0.5% (p = 0.28). Spread: the rule arm's spread across the three draws has median 0.29% and maximum 0.67%; the mean learned-minus-rule difference exceeds the rule spread in 8 of 12 conditions.

**W3 (Major). Retakes differ by arm; rerun with no retakes and no exclusions; why does the learned arm drop more frames?**
Summarised in Section V-A (first attempts) and Section IV-C, in full in Section S3. First attempts only, no retakes: median 0.57%, 12 of 12, p = 0.0005 (31 of 36 runs used as first attempts). Adding the two excluded delay conditions: 13 of 14, p = 0.009; the learned arm was 8.2% higher at one-period delay and 5.7% lower at three periods, with both arms failing to track (25.7 to 43.4 m/s). Frames: on first attempts the rule arm had median 10 frames and 8 of 36 runs above 16; the learned arm median 4, mean 38.8, 8 of 36 above 16. The difference in retakes came from four rule cells run beside other host jobs at seed 0, and from a few learned runs with large drop bursts; the energy difference and dropped frames are unrelated (r = -0.03, Section V-A).

**W4 (Minor). Detector 2 "met" rests on one clean hour.**
Agreed. One clean hour with no alarm bounds the rate below about 3 per hour at 95% confidence, which cannot show a rate under 1 per hour; about three clean hours without an alarm would be needed. That run was not made in this round. The Detector 2 row of Table S7 now reads "false alarms not demonstrated: 0 in 1 clean hour bounds the rate below about 3 per hour", and Sections IV-G2, VI and S2 say the false-alarm criterion is not demonstrated. The logged-trip result (flag up 59% of recorded time) already marks the detector as not field-ready.

**W5 (Minor). Forecasters selected and scored on the same validation data.**
Agreed. The models were chosen on the validation trips, and the seven sealed test trips (14,739 windows) were then opened once and scored without refitting (H, `scripts/rev_forecast_test.py`). Gains over persistence on the test trips: linear 15.5%, XGBoost 17.1%, LSTM 18.3%, Transformer 18.4% (validation: 14.5%, 14.6%, 15.9%, 16.6%). The order of the models is unchanged, every model clears G4 against the test persistence (15.684 kW), and the linear model keeps 84% of the Transformer's gain (87% on validation). The forecasting table in Section S1 has validation and test columns; Section IV-G1 gives the test gains.

**Q1. Detector 1: "1" or "162"?**
Both, on different runs. One false alarm in 1.26 clean hours on the target with white acceleration noise (week 12), and 162 in one clean 10-minute cycle with a slowly wandering acceleration channel (week 13). Table S7 and Section S2 give both with their conditions.

**Q2. 6 perturbations x 2 cycles = 12, but Table 6 says 14.**
The 14 runs are the 12 perturbed runs plus the nominal model on each of the two cycles. Table S10 and the text of Section III-D now say "6 variants on 2 cycles plus nominal, 14 runs".

**Minor. Table 1, sweep-pick row: 13 - 0 - 0 is not 12.**
A new "Other" column in Table S6 holds the one host-restart retake; the row now reads 13 | 0 | 0 | 1 | 12.

**Minor. SOC levels 0.85, 0.55, 0.25 differ from the nominal 0.80.**
Explained in Section III-D: 0.80 is the nominal start for the single-factor conditions; the SOC factor was set to span the rule's regions, from just below the 0.85 regeneration taper, through mid-range, to 0.25 near the 0.15 shed threshold, so none coincides with 0.80 by design.

## Reviewer 2

**W1 (Major). c_rr and c_d compensate; fix c_d and A, or fit with priors; report covariance.**
Both refits were made on the 127,000 training samples (H, `scripts/rev_refit_priors.py`; summarised in Section V-F, in full in Section S3 with a new row of Table S10). Free fit: c_d 0.2201, c_rr 0.01948, correlation between the two estimates -0.87. With c_d fixed at the published 0.29 and A at 2.38 m^2, c_rr fell to 0.01356 (1.5 times the coastdown value instead of 2.2) at a fit error of 4.39 kW against 4.32 kW, and the model then failed G2 on one validation trip (SOC error 3.55 pp) and one test trip (2.09 pp). With Gaussian priors on the published values (c_d 0.29 +/- 0.015, c_rr 0.0088 +/- 0.002) the data outweighed the priors and every estimate stayed within 0.3% of the free fit. The nominal standard errors (0.0011 on c_d, 0.0001 on c_rr) are reported with the caveat that they assume independent residuals at 0.1 s spacing and are too small. The ranking does not depend on the split: with the fixed-drag model as plant, all seven sensitivity variants on US06, HWFET and UDDS (21 runs) left the learned policy higher, by 0.16% to 1.43%. The paper says the logs prefer low drag and high rolling resistance but separate them poorly, and that a coastdown test (SAE J2263) would settle it.

**W2 (Major). Test trips never opened; 12 °C campaigns above the envelope; summer trips excluded.**
(a) The seven sealed test trips were opened once, on 5 December 2026, for G2 (H, `scripts/validate_plant.py --split test`): all seven pass; worst torque error 29.5%, worst power error 7.8%, worst terminal SOC error 1.19 pp; trip energy error median 5.1%, worst 7.3%. Section V-B and Table S10 report it. (b) Ambient: the ranking was rerun on the host at 0, 5 and 25 °C, each with the seven plant variants on US06, HWFET and UDDS; the learned policy used more energy in all 63 runs, by 0.11% to 2.46%. The 25 °C runs carry no cooling load, since none was identified, so they test the ranking, not absolute energy. Section V-F and the ambient row of Table S10 report it. (c) Summer trips: all 32 category-A trips fail the eligibility rule fixed before any fit, because the heater channel cannot be corroborated (no LIN channel in 26; CAN and LIN disagree in 6). Replayed anyway with the CAN channel taken at face value, as an exploratory check outside the gate (H, `scripts/rev_summer_trips.py`): Part A (torque) passes on 32 of 32, but the model under-predicts trip energy on all 32 (median 21.9%), Part B passes on 6 of 32 and terminal SOC on 18 of 32. The model does not hold in warm weather, most likely because cooling load is unidentified. Section VI states this and keeps the winter-only scope.

**W3 (Major). The DP solves a narrower problem than SAC.**
Section III-E now states the DP's restrictions (SOC as the only state, slow battery branch from a nominal forward run, ceiling at the motor maximum) where the DP is described, and replaces the DP-based headroom argument with the lower bound, which does not depend on those restrictions. Section IV-D reports the result.

**W4 (Major). The 10x loss is a speed-loop tuning effect; add a filtered-derivative baseline; state noise sigma.**
The shipped PID already low-passes its derivative (time constant 0.05 s); Section S2 now says so. New host variants (US06, five seeds, `scripts/rev_pid_variants.py`): no derivative cut the 10x loss from 9.74 to 5.71 Wh/km, a 0.2 s derivative filter to 6.74, and a proportional gain of 40 (a third) to 1.95 Wh/km at unchanged floor tracking. Sections IV-G2 and S2 now say part of the loss is a tuning choice and a retuned PID is a cheaper partial remedy. Noise sigma is stated: 0.02 m/s on speed (white), 0.05 m/s^2 on the simulated accelerometer, in Sections III-D and S2.

**W5 (Major). Missing literature.**
Added and verified: Sciarretta and Guzzella 2007; Onori, Serrao and Rizzoni 2016; Sciarretta, De Nunzio and Ojeda 2015; SAE J2263 (May 2020); Patterson et al. 2024 (JMLR); Schuirmann 1987 (for TOST). Hu et al. 2019, Liu et al. 2017 and Henderson et al. 2018 were checked and exist, but the authors keep references within five years except for classic originals, and an earlier round removed Liu 2017 and Henderson 2018 for that reason; their points are covered by Tang et al. 2024 (RL energy-management review), Wang et al. 2025 (LearningEMS, with hardware-in-the-loop runs), Agarwal et al. 2021 and Patterson et al. 2024. "None of the works cited here" is now limited explicitly to the works cited, and the text says a targeted (not systematic) search found PIL work on embedded processors whose deadlines and baselines could not be checked from the published text.

**Minor. Auxiliary priority in the fix is a modelling choice.**
Stated as one in Section IV-B.

**Minor. Eq. 6 has no covariance prediction.**
New equation in Section S2 after the prediction: P- = F P F' + Q with F = [1 dt; 0 1], Q = diag(q^2, q_d^2), and the update P = (I - K H) P-, H = [1 0].

## Reviewer 3

**W1 (Major). Hand-written faults; add automatically generated mutants; report mutation score and equivalent mutants.**
Done (H, `scripts/rev_mutation.py`, summary `docs/2026-12-05-revision/mutation-summary.json`; Algorithm 5, Section V-D, abstract and conclusion). Standard operators (arithmetic, relational, constant, min-max, unary, logical; Jia and Harman 2011) over every runtime function of the plant gave 243 mutants, each run alone against the unchanged audit. Equivalent mutants: 67 changed no output of any scenario under a differential oracle (1e-9 relative) and are reported as equivalent-or-latent, outside the score. Of the remaining 176 the audit killed 140, a mutation score of 79.5% (77.8%, 137, without the launch-and-stop probe); 12 of the 140 crashed the model, and group (i) alone killed 118. The 36 live mutants alter battery resistance and voltage terms, the rotating mass, the road-load sum, the heater load or initial state while keeping the energy account consistent; the paper said these are physics errors that validation against data must catch. In the third round (NEW-5, below) gate G2 was run on all 36: it caught 8.

**W2 (Major). Apply the audit to an open benchmark such as LearningEMS.**
Done, in Section V-E, with the detail and Table S12 in Section S3 (H, `scripts/rev_learningems_audit.py`, public code at commit 4bbba23). The code was changed only where it cannot run as published (placeholder data paths; an interpolation routine removed from current SciPy, replaced by clamped bilinear interpolation). Groups (i) and (ii) were run on the power-split hybrid model. Group (i) found three limits computed but not enforced: the pack current limit and engine torque limit are flagged but enter neither the dynamics nor the reward; the SOC update is clamped at 0 and 1, so an empty pack keeps delivering power; and the battery current uses a fixed 0.8 ohm in place of twice the internal resistance, understating current by 2.1% to 10.7% over SOC 0.4 to 0.9. Group (ii), a controller-free all-electric command, emptied the pack and then drew up to 1.40 kWh unbilled (WLTC), beating the published SAC actor on the benchmark's own score on all three cycles (0.35 against 4.94 L/100 km on WLTC). The published policies do not use the clamp (their reward keeps SOC in 0.5 to 0.85, and none reached SOC 0), but they exceeded the current limit by up to 40% and the engine limit by up to 5.0 N·m on up to 5% of steps, which the score does not see. The paper states that the audit found the fault family in an independently written model but not that a published result depends on it, and that only the hybrid model was examined. The findings have not yet been reported to the benchmark's maintainers.

**W3 (Minor). Simulation credibility and shortcut-learning literature.**
Added: Oberkampf and Roy 2010 and Sargent 2013 (verification versus validation, Sections II-B and V-F), Geirhos et al. 2020 and Lehman et al. 2020 (Section II-B), Jia and Harman 2011 (mutation testing, Sections II-B, III-F and V-D).

**W4 (Minor). Independence of verification.**
After the drafts were written, the authors went through every number in the manuscript, top to bottom, against the stored results and scripts, as part of continuous testing of the repository. Section VI now states this and what it does not cover: the faults, invariants and probe were written by the same authors after the original fault was known, so the checks are only partly independent of the fault they were built after. The two checks not designed by the authors are the automatically generated mutants of Section V-D and the open benchmark of Section V-E.

## Third round: further comments (NEW-2 to NEW-10) and remaining risks

**NEW-2 (Major). Battery energy in Eq. 7 is undefined; the F09 name is puzzling; "each checked in code" is not a proof.**
Section III-B now defines E_b as the net energy at the pack terminals, the integral of terminal voltage times current with recovered energy subtracted; losses inside the pack (R0 and the RC branch) are not billed but raise the current and SOC drawn. The reward term E_b,k is defined the same way. F09 billed the pack at its open-circuit voltage times current, which adds the R0 loss to the bill; its old name, "series-resistance loss not billed", described the opposite. It is renamed "Billed at EMF instead of terminal voltage" in the code, the fault matrix (regenerated, same detections) and Section V-D. "Each checked in code" is replaced by a pointer to a new Section S3, "Proof of the Lower Bound", which proves the three properties from the model's equations (trajectory invariance; exact billing, with a clamp on a charging current only raising the bill; recovery at most the braking power or 50 kW) and then the bound. Writing the proof tightened the class: it is now every policy under which the pack delivers the full request whenever the machine drives, so that neither the discharge ceiling nor the discharge-current limit binds, and the regeneration bound is stated as 50 kW, since the charge-current term (150 A x 398.4 V = 59.8 kW) never binds first.

**NEW-3. "At best match them" holds only in the no-binding class.**
Agreed. Section IV-D and the Conclusion now say "without giving up tracking", and IV-D gives the price of giving it up on US06: an 80 kW ceiling is 0.08% below the rules at 0.011 m/s tracking error (against 0.0013 m/s with an open ceiling), and 40 kW is 0.35% below at 0.52 m/s (H).

**NEW-4. "The same learner found 7.22%" overstates.**
Checked. The seed-3 learner trained under F01 gave 176.7133704505 Wh/km on US06 and 154.0674253413 on HWFET, equal to every digit to the originally deployed policy replayed under F01 (`docs/2026-12-05-revision/group-iv/learner-F01-s3-n200k.json` against `f01-original-actor.json`). Same seed, same settings and a fault that restores the old model's behaviour mean it almost certainly repeated the original training, so the paper now calls it a replay, not a replication; its weights were not kept, so the identity rests on the two scores. The independent count is two of four seeds (2.50% and 2.24%; the others 0.48% below and 0.81% above). The abstract, Sections IV-E and V-D, the conclusion, Section S3 and Table S11 now use this count.

**NEW-5. Run G2 on the 36 missed mutants.**
Done (H, `scripts/rev_mutation_g2.py`, summary `docs/2026-12-05-revision/mutation-g2-summary.json`). Gate G2, unchanged, with the identified parameters unchanged, ran on each mutant over the 7 validation and 7 test trips; a mutant counts as caught if G2 fails a trip that the unmutated model passes (the unmutated model fails only B08). G2 caught 8 of 36: seven in road load and one in regeneration, all on Part C and seven also on Part A. Of the 28 it missed, 17 moved its outputs but stayed inside its tolerances, among them all 11 battery mutants, and 11 changed nothing that G2 reads (this split was corrected in the fourth round; the earlier text omitted six mutants) (G2 replays logged torque and measured auxiliary load, so plant-composition and heater mutants do not reach it). The audit and G2 together caught 148 of 176 (84.1%); 28 escaped both. This goes against the earlier wording that trip validation "is the check for them"; Section V-D, Section VI and the conclusion now report the 8 and the 28.

**NEW-6. Were the LearningEMS maintainers told?**
No. Section V-E now says the maintainers had not been told of the clamp at the time of writing. The authors will decide whether to notify them before publication.

**NEW-7. Dropped frames look contradictory.**
Section V-C now gives both counts and how they relate: among the 24 new runs of each arm, 8 learned and 4 rule runs were retaken; over all 36 first attempts the arms are level at 8 each, and four of the rule arm's eight were runs made beside other host jobs, so the records do not support an arm effect. Section V-A uses the same "8 of 36 each" wording.

**NEW-8. 0.01% against 0.006%.**
Table 4 now reads 0.006% to 0.16%, as in Section IV-D, Table 3 and the conclusion.

**NEW-9. Abstract at the word limit.**
Trimmed from 250 to 239 words, with fewer numbers per sentence.

**NEW-10. Mutation score without crashes.**
Section V-D now also gives 128 of 176 (72.7%), counting only mutants a check flagged.

**Risk 1. Negative-result framing.**
The title is kept. The abstract now opens with the case and the audit, states the audit's results before the comparison, and closes on why the rules win; the introduction calls the audit the main contribution, because it is what makes any comparison on the model believable, and lists it first among the contributions.

**Risk 2. No hardware in the loop.**
Section VI now answers this by scope: the question is whether a learned gain is real or a model artefact, which PIL answers with the real processor and deadline; hardware in the loop would test absolute figures and the ranking under metered losses, which the paper does not claim.

**Risk 3. Dense prose.**
The headroom paragraph now gives percentages only, with the Wh/km pairs moved to Section S3; the price-of-tracking, group (iv) and mutation paragraphs were split into shorter sentences.

**Risk 4. Reliance on the supplement.**
Each main-text pointer to a supplementary table now carries a one-line summary: the origin of the model parameters, the run ledger (198 runs, 168 analysed, 12 delay, 17 frames, 1 restart), the revisions that bear on the main test, and the status of each audit group.

## Fourth round (6 December 2026)

**R1. AI-use disclosure; review rows in Table S8.**
On the authors' instruction the manuscript carries no acknowledgment section and no AI-use statement in this version; the authors will add whatever statement the venue's policy requires at submission. The Table S8 rows formerly labelled as review rounds are now labelled "Internal pre-submission review, round 1" to "round 4", since no journal review has taken place.

**R2. Fig. 6 column (iv) is empty while Section V-D says F01 was caught in 2 of 4 seeds.**
The column is the learner trigger at half training budget (100,000 steps), which was run for all 17 faults and caught none; the full budget was run for F01 only. The column header now reads "Audit (iv) learner, half budget", the caption says the column is at half budget, and the text before the figure says why.

**R3. Sign of the look-ahead ablation.**
The reviewer is right. With the channels the five seeds gave 155.12 Wh/km and without them 154.86, so removing the channels lowered energy by 0.262 Wh/km. Section IV-E now says so, with the interval for the change from removing them, -0.982 to +0.698 Wh/km (`docs/week11-sac-corrected.json`, field a3, which stores with minus without). Section III-B now also states that the deployed seed and every later learner are of the variant without the channels, and that the firmware feeds zeros on those inputs; Section IV-C says the best seed with the channels reached 154.08, and that seed 3 was the lowest of the arm matching the firmware.

**R4. The 36 missed mutants add to 30.**
The reviewer is right; six were left out. G2 caught 8. Of the 28 it missed, 17 moved its outputs but stayed inside its tolerances (11 in the battery model, two in plant composition, two in road load, two in the motor map) and 11 changed nothing that G2 reads. Section V-D and the third-round reply above are corrected, and `scripts/rev_mutation_g2.py` now writes the split to `docs/2026-12-05-revision/mutation-g2-summary.json`.

**R5. The bound for each of the 12 conditions.**
Done (H, `scripts/rev_bound_per_condition.py`, `docs/2026-12-06-revision/bound-per-condition.json`), with each condition built as the campaign builds it and three speed-noise draws. The rules sit 0.006% to 0.16% above the bound in every condition, largest in urban driving (0.16%) and downhill (0.14%), where regeneration fades below 2 m/s. The two concerns did not arise: at the 0.85 starting charge the SOC never rose above 0.85, so the taper never acted, and the maximum-recovery policy never reached the 150 A charge limit, downhill included. In nine conditions the rule arm and that policy agree bit for bit. In three the class assumption fails on at most 0.3% of steps: the rules' ceiling binds at low SOC, at ten times the noise floor and with the most aggressive driver, and in the last two the maximum-recovery policy meets the 350 A discharge limit and comes in up to 0.04% under Eq. 7. There the rules stay within 0.05% of that policy. Section IV-D gives this in brief and a new Section S3 subsection gives the table.

**R6. Terminal billing ignores the internal loss.**
The ranking was repeated on the energy drawn at the open-circuit voltage, found from each analysed run's start and end SOC (host check of the identity against the step-by-step integral: relative error 1e-6). The learned policy still used more in 12 of 12 conditions, median +0.49% (terminal: +0.50%), exact two-sided Wilcoxon p = 0.0005, and in 34 of 36 paired runs (terminal: 35 of 36). Uphill stays positive at +0.09%; the one run that changes sign is a brisk-driver draw that moves from +0.02% to -0.001%. Section IV-C now says this in one sentence, and the S3 table gives both scales per condition.

**R7. The 0.36% spread.**
Section IV-E now uses the figures defined in Section IV-C: the rule arm's spread across noise draws on the target, median 0.29%, largest 0.67%.

**R8. 0.504 m/s twice.**
Checked; the two values are different quantities that round alike. The sweep policy below the rules on US06 tracked to 0.5044 m/s (host), and the largest valid tracking error in the PIL campaign, with the most aggressive driver, was 0.5042 m/s (target).

**R9. The detector's flag dropped during persistent faults.**
Section IV-G now adds that the flag dropped while the fault persisted in 47 of the 120 caught runs.

**R10. "Giving up tracking buys at most a few tenths".**
Now "a constant ceiling that gives up tracking buys at most a few tenths of a percent", which is what the sweep measured.

**Small fixes.**
Eq. 7 now writes E_lb with the 1/D factor and defines D. Seed 3's channels: see R3. Reference [23] now reads "First Author et al." (the build script no longer writes "and et al." when an author list ends in et al.). The fragment in Section S1-C is now a full sentence. Section S3-C now says four criteria, as the main text does. Table S8 rows now carry round labels from 1 to 4. The blank area on supplement page 7 is removed. The claim in Section II-C was checked against the LearningEMS paper: its hardware-in-the-loop runs put a learned policy on a dSPACE prototyping controller and compare its outputs with the Python simulation, with no rule baseline in that loop and no deadline stated. The claim stands, and Section II-C now says this about LearningEMS explicitly.
