# SUPPORTING RESULTS FROM THE SAME LOOP {#sec:supporting}

Two parts of the study did not feed the energy manager but ran in the same loop on the same target. Their main results are summarised here; the full account, with every table and criterion, is in the supplementary material (Sections S1 and S2).

## On-Device Forecasting {#sec:forecast}

A forecaster predicted battery power 3 s ahead from the previous 3.2 s of eight logged signals, on the trip splits of Section @sec:plant. Gate G4 asked for an error 10% below persistence. Chosen on the validation trips and scored once on the seven sealed test trips, a linear regression gained 15.5% over persistence and the best network, a two-layer Transformer, 18.4%, so the linear model kept 84% of the gain for about 1.2% of the compute. On the target the Transformer took 36.46 ms per forecast, 64% more than the 22.28 ms predicted from its operation count (target-measured), so operation counts ranked the models correctly but would have set the wrong budget. Gate G5 is met only in part: the timed graph fits the 40 ms and 300 KB budgets, but the quantised model was not run through an embedded runtime on the target.

## Speed Estimation and Sensor-Fault Detection {#sec:estimation}

The only energy recovered in the study came from the speed loop. At ten times the sensor-noise floor, the rule-based manager on US06 lost 9.44 Wh/km (4.9%) because the speed controller turned noise into alternating drive and brake commands. A two-state Kalman estimator of speed and unknown acceleration cut that loss to 0.24 Wh/km on the target (PIL-evaluated). Filtering as such did most of the work: a first-order low-pass filter recovered nearly as much but tripled the clean tracking error, and on the host a speed controller with a third of the proportional gain cut the loss to 1.95 Wh/km without any filter (host-simulated). A bias-aware sensor-fault detector caught 120 of 120 injected faults within 0.5 s on the target, but on 70 logged trips its flag was up for 59% of recorded time, and one clean hour on the target cannot show its false-alarm criterion. It is not field-ready.
