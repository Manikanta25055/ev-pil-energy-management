# METHODOLOGY {#sec:method}

Fig. @fig:method-flow shows the pipeline: a vehicle model identified from logged trips, two energy managers on a microcontroller in the loop, a paired comparison and a lower bound, and an audit of the model that every comparison depends on. A learned result that departs from the rules by more than 2% opens the audit, and a fault it finds sends the work back to the model, which is corrected before the controllers are retrained and run again.

![fig:method-flow](paper/figures/fig-method-flow.png){width=page}
Caption: Methodology of the study, from logged trips to validation.

Every result carries one of three labels. Target-measured means a quantity of the processor itself, recorded while the code ran on the microcontroller: loop timing, computation time, counters and memory. PIL-evaluated means a vehicle outcome, such as energy in Wh/km, tracking error, battery current or a fault caught, that the host model computed while the controller ran on the target; it is a model figure, and no battery or vehicle was metered. Host-simulated means the host alone ran the controller and the model. Table @tab:platform-terms defines the other terms used for the experiments, among them plant, target, host, gate, arm and draw.

## Vehicle Model {#sec:plant}

The model was identified on a public archive of 70 trips of a BMW i3 [@i3data], logged every 0.1 s. Eligibility tests were fixed before any fit: state of charge (SOC) present, no charging, and two heater-power channels present and in agreement. The eligible trips were split by trip into sets for identification, validation and a sealed final test, which was opened once, after every model choice in the paper had been made. The Vehicle Energy Dataset (VED) [@ved] is used for a transfer check. The campaigns use three dynamometer schedules [@epacycles]: the Urban Dynamometer Driving Schedule (UDDS, 1369 s, 11.99 km), the Highway Fuel Economy Test (HWFET, 765 s, 16.51 km) and the aggressive US06 schedule (600 s, 12.89 km). Class 3b of the Worldwide harmonised Light vehicles Test Cycle (WLTC) is used for training and for the lower bound.

The force balance (@eq:plant-force) sets the acceleration, with mass $m$, rotational mass factor $\delta$, speed $v$, wheel force $F_{t}$, rolling and drag coefficients $c_{rr}$ and $c_{d}$, frontal area $A$, air density $\rho$ and grade $\theta$.

$$ m(1+\delta)\dot{v} = F_{t} - m g c_{rr}\cos\theta - \tfrac{1}{2}\rho c_{d} A v^{2} - m g \sin\theta $$ {#eq:plant-force}

Torque $T$ becomes wheel force through the gear ratio, wheel radius and drivetrain efficiency. Electrical power uses motor speed $\omega$ and an efficiency $\eta$ from a map identified on training trips only.

$$ P_{e} = T\omega/\eta(T,\omega) \;\; (T\omega > 0), \qquad P_{e} = T\omega\,\eta(T,\omega) \;\; (T\omega < 0) $$ {#eq:plant-motor}

The battery is a first-order equivalent circuit with terminal voltage $V_{t}$, open-circuit voltage $V_{oc}$ at SOC $s$, current $i$, resistance $R_{0}$ and an $R_{1}C_{1}$ branch; its open-circuit curve, branch values and current limits are assumptions.

$$ V_{t} = V_{oc}(s) - i R_{0} - v_{1}, \qquad \dot{s} = -\frac{i}{3600\,C_{b}}, \qquad \dot{v}_{1} = \frac{i}{C_{1}} - \frac{v_{1}}{R_{1}C_{1}} $$ {#eq:plant-battery}

The auxiliary load is 543 W at rest (identified from logged battery power) plus 127.3 W per degree below a 21 °C setpoint (fitted); the cooling slope is unidentified, because every eligible trip is colder than the setpoint. Regenerative braking returns a fraction of the braking power, limited by an assumed 50 kW ceiling and the pack's charge current. Table @tab:plant-params lists the parameters and the origin of each.

The model is validated by gate G2 (Algorithm @alg:g2), written before the fit. It replays each held-out trip along its logged trajectory and passes only if every trip meets all three parts. The same procedure, unchanged, scores the sealed test trips.

Algorithm: alg:g2 | Validation of the vehicle model against logged trips (gate G2).
> **Input:** identified model; a set of held-out trips (validation, or the sealed test set)
> **for** each trip **do**
>> Part A: invert torque from the logged speed; torque RMSE within 50% of the logged-torque standard deviation
>> Part B: drive the model with logged torque; battery-power RMSE within 10% of mean absolute power
>> Part C: terminal SOC within 2 percentage points (pp) of the logged value
> **return** pass only if every trip passes all three parts

## Energy Managers {#sec:controllers}

Two loops share the vehicle. An inner speed loop runs at 100 Hz and turns the speed reference into motor torque through a proportional-integral-derivative (PID) controller with a physics feedforward. A slower supervisory energy manager runs at 10 Hz and sends three numbers: the fraction of braking energy routed to the machine (regeneration blend $b$), a ceiling $P_{lim}$ on battery discharge power, and the fraction $d$ of the auxiliary load, mainly cabin heating, to shed. The energy manager cannot change the speed reference, so no controller can save energy by driving slower.

The rule-based energy manager (Algorithm @alg:rules) is a pure function of SOC and speed, with no memory. Regeneration is full below SOC 0.85, tapers to zero at 0.94 and fades out below 2 m/s so that stops stay predictable. The discharge ceiling is 125 kW above SOC 0.20 and falls to 40 kW at SOC 0.07. Shedding stays at zero above SOC 0.15 and rises to 30% as the pack empties. Two constants copy plant limits (0.94 and 0.07 are the battery's SOC bounds); the others were set by engineering judgement and not tuned against any test cycle.

Algorithm: alg:rules | Rule-based energy manager, called every 100 ms.
> **Input:** state of charge $s$, speed $v$
> $\tau(x; x_{1}, x_{0}) := \min(1, \max(0, (x - x_{0})/(x_{1} - x_{0})))$
> $b \leftarrow [1 - \tau(s; 0.94, 0.85)]\,\tau(v; 2, 0)$
> $P_{lim} \leftarrow 40 + 85\,\tau(s; 0.20, 0.07)$ kW
> $d \leftarrow 0.30\,[1 - \tau(s; 0.15, 0.07)]$
> **return** $(b, P_{lim}, d)$

The learned policy is trained with Soft Actor-Critic (SAC) [@haarnoja2018] (Algorithm @alg:sac). It observes eight scaled quantities: SOC, speed, acceleration, battery temperature, road grade, tracking error, and the mean and maximum of the next 3 s of reference-implied traction power. It outputs the same three numbers as the rules, mapped affinely from $[-1, 1]$ to the physical ranges. The reward at step $k$ is

$$ r_{k} = -\left( E_{b,k} + E_{a,k} + 5\,e_{v,k}^{2} + P_{pen,k} \right) $$ {#eq:reward}

where $E_{b,k}$ is the net energy drawn at the pack terminals in the step, negative when energy is recovered, $E_{a,k}$ the shed auxiliary energy at the price it saves, $e_{v,k}$ the tracking error and $P_{pen,k}$ the penalties for excess current and low SOC. The actor is a network of shape 8-64-64-3 with 4,931 parameters, and at test time it acts with its mean action, so no exploration noise enters an evaluation. Table @tab:ems-hyper lists every setting of both managers. A variant with the two look-ahead channels held at zero tests whether they matter. The deployed policy and every later learner use that variant, and the firmware feeds zeros on those two inputs.

Algorithm: alg:sac | Training, selection and deployment of the learned policy.
> **Input:** training cycles WLTC class 3b and UDDS; validation cycle HWFET; seeds 0 to 4
> **for** each seed $k$ **do**
>> train SAC on the host model for 200,000 steps in 30 s episodes, with the reward of (@eq:reward)
>> score the actor's mean action on HWFET on the comparable scale
> select the seed with the lowest HWFET energy; US06 is never used for selection (rule fixed 2026-09-02; Table @tab:platform-revisions)
> export the weights to a C header; check firmware outputs against the host network
> build one firmware image per controller; a policy-step counter confirms which one runs

Both controllers are ranked on a comparable energy scale, in Wh/km over the distance $D$ driven:

$$ E = \frac{E_{b} + E_{shed}}{D} $$ {#eq:comparable}

where $E_{b}$ is the net energy at the pack terminals, the integral of terminal voltage times battery current with recovered energy subtracted, and $E_{shed}$ is the cabin heat that was shed, charged back at exactly the energy it saved. Losses inside the pack, in $R_{0}$ and the RC branch, are not billed; they lower the terminal voltage and so raise the current and the SOC drawn for the same terminal energy. Energy drawn at the open-circuit voltage includes them and is the physically complete scale; terminal energy is the convention here, and the ranking is repeated on the complete scale in Section @sec:ems. A policy that switches the heater off cannot look efficient.

## Processor-in-the-Loop Platform {#sec:platform}

An ESP32-S3 [@esp32s3] runs the control firmware and must answer before a wall-clock deadline. It receives its inputs over the chip's native USB serial port (USB CDC), in frames checked by a 16-bit cyclic redundancy check (CRC-16). A host laptop (Apple M2, macOS) simulates the vehicle, motor, inverter, battery, driver and sensors, and faults are injected in software.

In each 10 ms period (Fig. @fig:platform-architecture) the target, as clock master, sends a step request. The host adds seeded sensor noise to the plant state and replies with a frame of 11 floating-point values. The target returns four: torque, regeneration blend, power limit and auxiliary derate. The host steps the model and logs the result. The firmware acts on the latest state already held and reads replies for at most 1 ms (pipelined mode), so the controller acts on a measurement 10 ms old.

![fig:platform-architecture](paper/figures/fig-platform-architecture.png){width=page}
Caption: Processor-in-the-loop arrangement, with the simulated host on the left and the real target on the right.

The target is an ESP32-S3 N16R8 board (chip revision v0.2, 16 MB of flash, 8 MB of pseudo-static RAM). It has two Xtensa LX7 cores at 240 MHz and 512 KB of internal static RAM, from which the firmware runs; the pseudo-static RAM was disabled in every build. Its FreeRTOS firmware runs four tasks. The speed loop has core 0 and the highest priority. Core 1 hosts the energy manager and an inference task at 10 Hz and a diagnostic task at 2 Hz, so inference cannot delay control. In some builds the speed loop also runs a speed estimator and a sensor-fault detector (Section @sec:estimation); the forecaster drawn on the target side was benchmarked there but is not part of the shipped image. Which energy manager runs is a compile-time choice, so a campaign needs one image per controller. Anything written twice, in Python and in C, has a parity test, and the host is kept idle during a campaign.

## Experimental Design and Statistics {#sec:design}

A campaign sweeps six factors one at a time from a US06 baseline at 12 °C, at three levels each. The factors are driving cycle (UDDS, HWFET, US06), road grade (+0.03, 0 and -0.03 rad), starting SOC (0.85, 0.55, 0.25), sensor noise (1x, 3x and 10x the floor), communication delay (none, 10 ms, 30 ms) and driver aggression (a time scaling of the reference by 1.0, 1.25 and 1.5). Every other factor stays at the baseline, whose starting SOC is 0.80. The SOC levels span the pack, from just below the 0.85 regeneration taper to the region where the rules approach their 0.15 shedding threshold by the end of a cycle. Sensor noise is Gaussian and is added to every measured channel of the state frame, not to the speed reference; at the floor its standard deviation is 0.02 m/s on speed, 0.05 m/s² on acceleration, 0.001 on SOC, 0.5 A on current, 0.5 V on voltage, 0.2 °C on ambient and battery temperature, 0.0005 rad on grade and 5 W on auxiliary power.

Table: tab:platform-terms | Terms used for the experiments. | width=col
| Term | Meaning |
|---|---|
| Plant | The simulated vehicle (chassis, motor, inverter, battery, heater) that the controllers act on |
| Target, host | The ESP32-S3 that runs the controllers; the laptop that simulates the plant |
| Gate | A pass criterion written before its experiment (G1 to G5; Table @tab:platform-gates) |
| Policy | The learned energy manager, a trained SAC actor network |
| Arm | One controller under test (rule-based or learned energy manager; baseline loop, low-pass filter or Kalman estimator) |
| Setting, cell | One factor at one level, run once per arm in a campaign |
| Condition | A distinct physical scenario; several settings can be the same condition |
| Draw | One noise realisation, set by a seed; draws 0, 100 and 200 are paired across arms |
| Block | The runs of the estimator study that share one pair of noise seeds |
| Campaign | One pass over all cells on the target with one firmware image per arm |
| Retake | A run repeated because the first attempt exceeded 16 dropped frames |
| Comparable scale | Battery energy plus shed cabin heat charged back at the energy it saved, in Wh/km |

Each setting runs once per arm, 36 runs per campaign. Five settings reach the same nominal US06 condition through different factors, so the settings hold fewer distinct conditions than cells. A setting in which neither controller follows the cycle, with a tracking error of 1 m/s or more, leaves the valid set; this rule was set after the first runs were seen (Table @tab:platform-revisions). Each condition is then repeated with noise seeds offset by 100 and 200, so that it has three independent paired draws. The statistical unit is the condition. For each draw $j$ of condition $c$ the paired difference on the comparable scale is

$$ \Delta_{c,j} = 100 \left( \frac{E_{learned,c,j}}{E_{rules,c,j}} - 1 \right) \% $$ {#eq:paired}

The three draws are averaged, and an exact two-sided Wilcoxon signed-rank test runs over the condition means, with a percentile bootstrap 95% interval for the median from 20,000 resamples. An exact Wilcoxon version of the two one-sided tests (TOST) procedure [@schuirmann1987; @wellek2010] asks the converse question, whether the arms are equivalent within ±0.5% or ±1%. These margins were chosen after the three-draw results were seen (Table @tab:platform-revisions). A run with more than 16 dropped frames is taken once more, a rule also set after results were seen; Section @sec:validation repeats the main test without either rule.

Criteria were written down before the experiments they govern, and a result that misses one is reported as a miss. The five gate criteria were committed at 20:39 on 2026-08-30, before any gate was measured; G2 was split into three parts at 22:58 the same day, in the commit that holds its first results (Table @tab:platform-revisions). For each criterion the repository history also records whether related data had been seen when it was written. The comparison of the two energy managers had no outcome criterion, only the requirement that every run be recorded, so it is descriptive. The later three-draw test was fixed before its runs, with the learned arm called higher if $p < 0.05$.

Three further designs test the learner rather than the model. A retraining sweep repeats Algorithm @alg:sac with five seeds of the original settings and three seeds each of six variants: three times the training budget, a learning rate of $10^{-4}$, a discount of 0.9, a fixed entropy coefficient of 0.01, a 256-256 hidden network, and twice the reward weight on shed heat. Six more policies halve and double the tracking weight. The closest policy under the deployed selection rule then runs on the target. A sensitivity design applies six plant variants one at a time (published rolling coefficient, rotational factor of 0, regeneration ceiling at 0.8 and 1.2 times, drivetrain efficiency 3 points either side) with both controllers kept on the nominal model.

## Lower Bound Under a Fixed Speed Profile {#sec:bound}

A feasible policy bounds the least attainable energy from above only, so it cannot by itself bound the headroom over the rules. The argument therefore has two parts: a lower bound that holds for every policy in a stated class, and a feasible policy that attains it.

The class is every energy-management policy under which the pack delivers the full power requested whenever the machine drives, so that neither the discharge ceiling nor the discharge-current limit binds. Three properties of the model define what such a policy can change, and Section @sec:s-bound-proof derives each from the model's equations. First, acceleration depends on torque and grade only, and the friction brakes take whatever braking the machine does not. The model reduces torque only when the pack falls short, so every policy in the class produces the same torque and speed sequence. Second, battery current is solved exactly for the requested terminal power, so billed power equals machine power plus auxiliary power, and exceeds it when the charge-current limit cuts recovery. Shed heat is charged back exactly, so shedding cancels on the comparable scale. Third, the energy recovered at each step is at most the smaller of the braking electrical power and the 50 kW regeneration ceiling; the charge-current limit and the upper SOC limit can only lower it.

Proposition. For a fixed cycle, starting SOC and ambient temperature, every policy in the class uses at least

$$ E_{lb} = \frac{1}{D} \sum_{k} \left[ P^{+}_{e,k} + P_{a,k} + \max\left(P^{-}_{e,k}, -\bar{P}_{r}\right) \right] \Delta t $$ {#eq:bound}

on the comparable scale, where $D$ is the common distance, $P^{+}_{e,k}$ and $P^{-}_{e,k}$ are the motoring and braking electrical power of the common trajectory, $P_{a,k}$ is the full auxiliary load and $\bar{P}_{r}$ = 50 kW is the regeneration ceiling. The constant policy that recovers as much braking energy as the pack accepts belongs to the class, so if it attains $E_{lb}$ it is optimal in the class.

The bound is evaluated at a starting SOC of 0.80 and 12 °C without sensor noise on WLTC class 3b, UDDS, HWFET and US06. A dynamic-programming (DP) reference [@bellman1957] gives a second, feasible policy. It solves a narrower problem, with SOC as its only state, the slow branch of the battery model taken from a nominal forward run and the ceiling held at the motor maximum. A policy outside the class lowers its ceiling until it binds; a controller-free sweep of constant ceilings prices that choice in tracking.

## Physical-Consistency Audit {#sec:checks}

The audit asks whether every command a controller sends acts on the model's physics as well as on its energy account. It has four groups (Algorithm @alg:audit). Group (i) checks limits and conservation on recorded runs: traction may never exceed what the battery supplied, a binding limit must remove torque, and regeneration must respect its ceiling, the charge current and the SOC bound, checked against an oracle that does not call the plant's own helpers. Group (ii) holds each command constant with no controller in the loop and sweeps it; a lower bill must carry a physical cost. Group (iii) checks that a limit that never binds leaves every output bit-identical. Group (iv) opens an audit whenever a learned result departs from the rules by more than 2% in either direction. The scenarios are the standard cycles plus a synthetic probe, a launch to 33 m/s at 4 m/s² and a hard stop at low SOC, which drives every limit to binding.

Algorithm: alg:audit | Physical-consistency audit of a plant model.
> **Input:** plant model $M$; scenarios $\mathcal{S}$ (standard cycles and the launch-and-stop probe); rule-based energy $E_{rules}$
> **(i)** **for** each run in $\mathcal{S}$: assert traction $\le$ supplied power minus auxiliary load; a binding limit reduces torque; regeneration within its limits (independent oracle)
> **(ii)** **for** each command $u \in \{P_{lim}, b, d\}$: hold $u$ constant over a sweep, no controller; assert billed energy falls only with a physical cost
> **(iii)** rerun with a limit that never binds; assert every output is bit-identical
> **(iv)** **if** $|E_{learned} / E_{rules} - 1| > 2\%$ **then** open an audit
> **return** the checks that failed

Table @tab:audit-checklist condenses the audit for use on another plant: what each group needs, what it must show to pass, and how long it took for this model on the host laptop.

Table: tab:audit-checklist | The four audit groups as a checklist for another plant model. | width=col
| Group | Needs | Pass condition | Time |
|---|---|---|---|
| (i) Limits and conservation | Plant; standard cycles and the launch-and-stop probe | Traction within supplied power less auxiliary load; a binding limit removes torque; regeneration within its limits | 42 s |
| (ii) Controller-free sweeps | Plant only; each command held constant | A lower bill comes with less motion or another physical cost | 31 s |
| (iii) Non-binding invariance | Plant only; a limit above any demand | Every output bit-identical | 5 s |
| (iv) Reference trigger | One trained policy; rules or a feasible reference | Learned within 2% of the rules | One training run, 8 to 47 min |

The audit was written after the fault reported in Section @sec:artefact, so it could be tuned to that fault alone. It is therefore tested the way mutation analysis tests a test suite [@jia2011; @petrovic2021] (Algorithm @alg:faults). Seventeen faults of the same family are planted one at a time in the corrected model, each a one-line error of the kind that produced the original. Then automatic mutants, produced by standard operators at every applicable site of every runtime function of the plant, test the audit on faults that nobody chose. Each fault and mutant is installed alone and every check runs unchanged against it (host-simulated). Finally, groups (i) and (ii) run on a model nobody here wrote, the power-split hybrid model of the open LearningEMS benchmark [@wang2025learningems], from its public code, changed only where it cannot run as published.

Algorithm: alg:faults | Testing the audit with planted faults and automatic mutants.
> **Input:** corrected model $M$; planted faults $F_{1}, \dots, F_{17}$; operators $\mathcal{O}$ (arithmetic, relational, constant, min-max, unary, logical)
> **for** each $F_{j}$ **do** install $F_{j}$ alone; run the earlier safeguards and Algorithm @alg:audit; record which checks flag it
> generate mutants by applying each operator in $\mathcal{O}$ at every applicable site of the plant
> **for** each mutant $m$ **do**
>> run all scenarios; **if** no output differs from $M$ by more than $10^{-9}$ (relative) **then** mark $m$ equivalent or latent
>> **else** run groups (i), (ii) and (iii) in order until the first alarm; a crash counts as caught
> **return** mutation score = caught / observable mutants
