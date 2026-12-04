#pragma once
#include <stdint.h>

#define CTRL_PERIOD_MS    10

/* How the control task obtains the plant state.

   0  synchronous: send a request and block for the reply inside the same
      10 ms slot. Simple, and it ties the control deadline to the host's
      scheduling tail. Gate G3 measured six missed replies in 59,650 loops
      this way, all inside one minute on an otherwise idle laptop, and the
      misses were the host's rather than the device's.

   1  pipelined: request the next state, act on the most recent state already
      held, and read replies without blocking. The control period is then
      independent of host latency. The cost is one sample of age on the state,
      which is 10 ms, and that is a real cost rather than a free win: it is
      the same quantity spec 6.5 injects deliberately as a communication-delay
      scenario.

   Both are built so the comparison is a rebuild rather than a rewrite, and so
   that the loop the paper reports is the loop that was measured. */
#ifndef CTRL_PIPELINED
#define CTRL_PIPELINED 1
#endif
/* Low-pass coefficient on measured speed ahead of the speed loop. 1.0 is no
   filter, which is the loop every gate and campaign before October 2026 was
   measured on. A noisy speed measurement makes the loop chase the noise with
   torque; see docs/superpowers/specs/2026-10-06-decision-model-design.md.

     ./scripts/arduino_build.sh -DSPEED_FILTER_ALPHA=0.30f   the fixed-filter arm */
#ifndef SPEED_FILTER_ALPHA
#define SPEED_FILTER_ALPHA 1.0f
#endif
/* What turns the measured speed into the speed the loop controls on.

   0  the first-order filter above (which at alpha 1.0 is nothing at all)
   1  Kalman estimate with a fixed noise assumption            (arm B3)
   2  Kalman estimate that measures the noise from the jitter  (arm B3a)
   3  as 2, with a second state for acceleration the model
      does not know about                                      (arm B5)
   4  as 3, with the speed-sensor fault detector on top        (arm B6)
   5  as 3, with the detector that lives with a real
      acceleration channel                                     (arm B7)
   6  as 5, with the rule monitor around it                    (B7 + A2)

   The settings are the ones scripts/run_speed_arms.py chose on a training
   cycle (docs/week11-speed-arms-tuned.json). The mode is reported in the
   DIAG frame as `speed_est_mode`, so a run cannot be filed under an arm the
   board was not running.

     ./scripts/arduino_build.sh -DSPEED_KALMAN=4 */
#ifndef SPEED_KALMAN
#define SPEED_KALMAN 0
#endif
#define KALMAN_FIXED_Q_MPS     0.0005f
#define KALMAN_FIXED_R_MPS     0.06f
#define KALMAN_ADAPT_Q_MPS     0.002f
#define KALMAN_ADAPT_R0_MPS    0.02f
#define KALMAN_R_FLOOR_MPS     0.005f
#define KALMAN_QD_MPS2         0.02f
#define KALMAN_DR_TAU_S        2.0f
#define INFER_PERIOD_MS  100

/* Set by -DINFER_DUMMY_LOAD=0: drop the ~830 us stand-in load from infer_task.
   It stands in for a forecaster that is not deployed, so on the shipped stack
   it only burns core 1. It stays on by default because the week 7 and A4
   results were measured with it, and FAULT_INJECT=1 keeps it regardless:
   that build's overrun is the same loop made longer. */
#ifndef INFER_DUMMY_LOAD
#define INFER_DUMMY_LOAD 1
#endif
#define EMS_PERIOD_MS    100
#define DIAG_PERIOD_MS   500

/* Deadline handling, spec 4.4. Ablation A4 turns this off and measures what
   it was worth, so it is a compile-time switch rather than a rewrite.

   Three distinct failures, three distinct responses, three distinct counters.
   Collapsing them into one "fault" state is how a controller ends up limping
   because a diagnostic task was late.

     ctrl_fallback  the 100 ms outer loop has not published a setpoint inside
                    its staleness window. The rule-based manager runs inside
                    the control task instead. Tracking is unaffected; only the
                    energy-management command changes.
     limp           the plant state itself is stale beyond STALE_LIMIT_STEPS.
                    Acting on an arbitrarily old speed measurement is worse
                    than not acting, so torque is ramped to zero and the
                    integrator is frozen.
     ems_fallback   inference overran its budget, so the policy output for
                    this outer step does not exist. The energy manager emits
                    the rule-based action for that step. */
#ifndef FALLBACK_ENABLED
#define FALLBACK_ENABLED 1
#endif

/* Fault injection, for the week 7 hardware verification of the fallback path.

   A fallback path that has never been taken is a claim, not a result. Two of
   the three failures cannot be induced from the host -- the outer loop going
   quiet and inference overrunning both happen entirely on the device -- so a
   test build injects them on a fixed schedule and the host checks that the
   counters move by the amount the schedule implies. The third, a stale plant
   state, the host induces itself by not answering.

   0  normal firmware
   1  scheduled faults: after FAULT_EMS_AT_S the energy manager stops
      publishing for FAULT_WINDOW_S; after FAULT_INFER_AT_S inference overruns
      its budget for FAULT_WINDOW_S
   2  hang the control task after FAULT_WDT_AT_S, so the task watchdog fires.
      This one resets the board, which is the point: the evidence is the boot
      reason in the next DIAG frame. */
#ifndef FAULT_INJECT
#define FAULT_INJECT 0
#endif
#define FAULT_EMS_AT_S     20
#define FAULT_INFER_AT_S   40
#define FAULT_WDT_AT_S     20
#define FAULT_WINDOW_S      2

/* Three outer periods. One late setpoint is normal jitter; three in a row is
   an outer loop that has stopped answering. */
#define EMS_STALE_LIMIT_US  (3 * EMS_PERIOD_MS * 1000)
/* Five control periods of no fresh state. At 100 Hz that is 50 ms, about the
   distance a car covers in a metre at urban speed. */
#define STALE_LIMIT_STEPS   5
/* Torque removed per control step while limping: a full-scale command bleeds
   off in 250 ms rather than being dropped, which would be a step input into
   the driveline. */
#define LIMP_RAMP_NM        10.0f
/* A loop is late against its own deadline when the realised period exceeds
   the nominal by more than this. Same 1 ms the G3 jitter criterion uses. */
#define CTRL_LATE_US        1000u

typedef struct {
    float    v_mps, a_mps2, soc_frac, i_batt_a;
    float    v_batt_v, t_ambient_c, grade_rad, p_aux_w;
    float    v_ref_mps, a_ref_mps2, t_batt_c;
    uint32_t seq;
    uint32_t host_t_us;
    uint32_t rx_t_us;
} plant_state_t;

/* Bytes of STATE payload: eleven floats. The reference speed and its
   derivative are sent by the host because the plant owns the road and the
   driver; the controller owns only how it follows them.

   `t_batt_c` joined the frame in week 10, when the SAC actor was deployed.
   The policy observes pack temperature and nothing on this chip can derive
   it, so without it the actor would have to be fed a substitute for one of
   the eight inputs it was trained on. Keep this in step with
   evpil.protocol.STATE_FIELDS; tests/firmware/test_state_frame_parity.py
   fails if they diverge. */
#define STATE_PAYLOAD_BYTES  44
#define ACT_PAYLOAD_BYTES    16

/* Absolute deviation of the realised control period from CTRL_PERIOD_MS, in
   microseconds. Mirrored by JITTER_BIN_EDGES_US in evpil/protocol.py; the two
   must stay in step or the host will label the bins wrongly. Gate G3 is stated
   as a p99, and a percentile needs a distribution, so the MCU keeps one. */
#define JITTER_N_BINS  13
extern const uint32_t k_jitter_edges_us[JITTER_N_BINS - 1];

typedef struct {
    uint32_t loop_count;
    uint32_t rx_timeouts;
    uint32_t rx_bad;
    uint32_t infer_deadline_misses;
    uint32_t ctrl_wcet_us;
    uint32_t infer_wcet_us;
    uint32_t rtt_max_us;
    uint32_t period_min_us;
    uint32_t period_max_us;
    uint32_t stale_steps;          /* loops that acted on a state older than one step */
    uint32_t stale_worst;          /* longest run of consecutive stale loops */
    uint32_t ctrl_late;            /* loops whose own period exceeded nominal by CTRL_LATE_US */
    uint32_t ctrl_fallback_steps;  /* loops that ran the rule manager because the outer loop was stale */
    uint32_t limp_steps;           /* loops that ramped torque down on a stale state */
    uint32_t ems_fallback_steps;   /* outer steps that used the rule action after an inference overrun */
    uint32_t boot_reason;          /* esp_reset_reason() at startup; watchdog resets show up here */
    uint32_t actor_steps;          /* outer steps the deployed SAC actor answered */
    uint32_t actor_wcet_us;        /* worst single actor inference on silicon */
    /* The discharge power ceiling the energy manager actually applied, in
       watts, over the whole run. Added 2026-09-21 after the PIL campaign put
       the learned controller 8% ahead of the rule manager on energy with a
       lower peak current in every setting: the explanation was that it limits
       power and the rule manager does not, and nothing recorded the limit, so
       the explanation could not be checked. `p_limit_max_w` is the direct
       test -- a manager that never limits pins its ceiling at maximum for the
       whole run. Keep in step with evpil.protocol.DIAG_FIELDS. */
    uint32_t p_limit_min_w;
    uint32_t p_limit_mean_w;
    uint32_t p_limit_max_w;
    /* The speed estimator this image was built with (SPEED_KALMAN), and what
       its fault detector did: control steps spent with the flag up, and the
       number of times it went up. Both stay 0 in every mode but 4. Keep in
       step with evpil.protocol.DIAG_FIELDS. */
    uint32_t speed_est_mode;
    uint32_t sensor_flag_steps;
    uint32_t sensor_alarms;
    /* The most recent alarm: which test raised it (1 gross, 2 frozen,
       3 mean), the loop it was raised on, the speed reading then in mm/s and
       the size of the window's mean gap in mm/s. One false alarm on a healthy
       sensor in the first board campaign could not be explained without
       these. */
    uint32_t sensor_alarm_test;
    uint32_t sensor_alarm_loop;
    uint32_t sensor_alarm_v_mmps;
    uint32_t sensor_alarm_gap_mmps;
    uint16_t jitter_hist[JITTER_N_BINS];
} diag_stats_t;

void tasks_start(void);
