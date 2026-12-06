# ON-DEVICE FORECASTING: ACCURACY AGAINST COST {#sec:s-forecast}

This section gives the full forecasting results summarised in Section @sec:forecast. A forecast of battery power for the next few seconds has to run on the same microcontroller as the control loop, so the question here is how accurate such a forecast can be and what each model costs on the ESP32-S3. The energy manager of Section @sec:ems did not use any of these forecasters. Accuracy was computed on the host from validation trips (host-simulated); timings marked target-measured were taken on the target. Models were chosen on the validation trips; the seven test trips were opened once, after that choice, and scored without refitting.

## Task and Safeguards

The task is to predict battery power at each of the next 30 samples, a horizon of 3.0 s at 10 Hz, from the preceding 32 samples (3.2 s) of eight signals: speed, acceleration, state of charge (SOC), battery current, battery voltage, ambient temperature, road grade and auxiliary power. Splits are by trip: 55,125 training windows from 19 trips, 29,252 validation windows from 7 trips and 14,739 test windows from 7 trips.

Three safeguards were fixed before any model was fitted. Battery power is voltage times current and both are inputs, so inputs end at sample 32 and targets begin at sample 33, which an automated test asserts. A ridge regression on 257 inputs (256 lagged values and a bias), 7,710 weights for the 30 outputs, scored an $R^{2}$ of 0.4018 on real targets and $-0.0044$ on shuffled ones. Persistence holds the last value. It gives 13.219 kW of root-mean-square error (RMSE) at 3 s, and gate G4 requires 10% below that, or 11.897 kW.

## Accuracy Against Cost

The ladder runs, in order of cost, from persistence to linear regression, gradient-boosted trees (XGBoost) [@chen2016], a one-layer long short-term memory network (LSTM) [@hochreiter1997] and a two-layer Transformer encoder [@vaswani2017]. Table @tab:forecast-ladder gives the result. Each neural model is scored at its best validation epoch, so its error is slightly optimistic. In Table @tab:forecast-ladder the error is host-simulated on validation and test trips, latency is target-measured where stated and otherwise estimated from operation counts, and size counts one byte per parameter.

Table: tab:forecast-ladder | Forecast error at 3 s and cost on the ESP32-S3 for each model. | width=page
| Model | Validation error (kW) | Validation gain (%) | Test error (kW) | Test gain (%) | Size (KB) | Latency (ms) | Share of 40 ms budget (%) |
|---|---|---|---|---|---|---|---|
| Persistence | 13.219 | 0 | 15.684 | 0 | 0 | 0 | 0 |
| Linear regression | 11.308 | 14.5 | 13.253 | 15.5 | 7.5 | 0.26 (estimated) | 0.6 (estimated) |
| XGBoost | 11.290 | 14.6 | 13.001 | 17.1 | about 3,658 | not applicable | not applicable |
| LSTM | 11.120 | 15.9 | 12.817 | 18.3 | 20.4 | 35.07 (target-measured) | 88 |
| Transformer | 11.029 | 16.6 | 12.793 | 18.4 | 17.9 | 36.46 (target-measured) | 91 |

Every fitted model passes G4, but linear regression cleared it before the larger models existed and gives 87% of the Transformer's gain for 1.2% of its estimated compute. XGBoost is about twelve times over the 300 KB memory budget. Seed spread within a model, 0.038 to 0.174 kW, is as large as the gaps between the top three. On the test trips every error is higher, since those trips are harder for persistence as well (15.684 kW), but the order of the models is the same, every model still clears G4 against the test persistence, and the linear model keeps 84% of the Transformer's gain. The test spread between seeds, 0.096 kW for the Transformer and 0.152 kW for the LSTM, is again larger than the 0.024 kW gap between those two models.

## Cost on the Target

The first Transformer cost, 22.28 ms, was the multiply-accumulate count divided by the throughput measured on the target. The same network in 8-bit C then took 36.46 ms per forward pass on the vendor-framework build, 91% of the 40 ms budget of gate G5, and 35.03 ms on the Arduino core (target-measured). The measurement was 64% above the estimate. Softmax, which needs 1,024 exponentials per head in each of four heads and two layers, and layer normalisation together account for 7.89 ms of the 14.18 ms gap, and the rest is not explained in the record. The LSTM has no softmax and was further off, 19.84 ms estimated against 35.07 ms measured, so the optimism lies in the method, not the architecture. Operation counts can rank models but should not set budgets. The timed code uses fixed weights, so it times the graph only.

Rounding weights and activations to 8 bits [@jacob2018] raised the error of the final-epoch model from 11.051 kW to 11.156 kW, a loss of 0.95%, and shrank the stored model 3.6 times, from 71.7 KB to 20.2 KB (host-simulated); the stored model keeps one byte per weight and four per bias, so it is larger than the 17.9 KB of Table @tab:forecast-ladder, which counts one byte per parameter. The timed graph needs 28,894 bytes, 9.4% of the memory budget. Gate G5 is not closed in full. The converted model has not been run through an embedded runtime on the target, so the 8-bit accuracy is a host figure only.

A physics-informed loss [@raissi2019] and distillation from a larger teacher [@hinton2015] added nothing to accuracy on the host (11.057 against 11.052 kW, and 0.20% to 0.89% worse).
