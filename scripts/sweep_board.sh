#!/usr/bin/env bash
# Board rerun of the retraining-sweep pick (docs/2026-12-04-sac-sweep).
#
#   scripts/sweep_board.sh data/actors/sweep/sac-gamma0.9-seed11.npz gamma0.9-seed11
#
# Flashes the given actor in place of the deployed one, runs the 12 distinct
# conditions of the corrected campaign at noise-seed offset 100 (the same
# cells, seeds, build switches and re-run rule as the 2026-10-14 repeats, so
# the rule arm of docs/2026-10-14-pil-repeats-rule-s100.json is its paired
# baseline), then restores the deployed header and the normal actor image.
# The deployed header is copied aside and restored in an EXIT trap.
set -u
cd "/Users/manikantagonugondla/Desktop/EV Drives Improvement"
ACTOR=$1
NAME=$2
HDR=firmware/main/sac_actor_weights.h
BAK="$HOME/.cache/evpil/sac_actor_weights.h.sweep.bak"
PORT=/dev/cu.usbmodem101
LOGDIR=docs/2026-12-04-sac-sweep
OUT=$LOGDIR/pil-$NAME-s100.json
LIMIT=16
mkdir -p "$HOME/.cache/evpil"

restore_header() { cp "$BAK" "$HDR"; }
trap restore_header EXIT INT TERM
cp "$HDR" "$BAK"

count() { python3 -c "import json
try: print(len(json.load(open('$1'))['runs']))
except Exception: print(0)"; }

# Generate the header for the sweep actor, build and flash, restore at once.
PYTHONPATH="src:." python3 - "$ACTOR" "$HDR" <<'PY' || exit 1
import sys
from evpil.control.actor import Actor, write_c_header, actor_checksum
from scripts.identify_params import params_from_json
a = Actor.load(sys.argv[1])
p = params_from_json("data/i3_params.json")
write_c_header(a, sys.argv[2], p_limit_hi_w=p.motor.power_max_w)
print("header written for", sys.argv[1], "checksum", actor_checksum(a))
PY
EVPIL_ARDUINO_DIR="$HOME/.cache/evpil-arduino-sweep-$NAME" EVPIL_PORT="$PORT" \
    ./scripts/arduino_build.sh --flash -DFAULT_INJECT=0 -DFALLBACK_ENABLED=1 \
    -DSPEED_KALMAN=0 -DSPEED_FILTER_ALPHA=1.0f > "$LOGDIR/board-$NAME-build.log" 2>&1
RC=$?
restore_header
[ "$RC" -eq 0 ] || { echo "BUILD FAILED"; exit 1; }
git diff --quiet -- firmware/ || { echo "firmware/ dirty after build"; exit 1; }
echo "$(date '+%H:%M') $NAME image flashed"

CELLS=(--cell driving_condition/urban --cell driving_condition/highway
       --cell driving_condition/aggressive_mixed --cell road_grade/uphill
       --cell road_grade/downhill --cell battery_state/high
       --cell battery_state/medium --cell battery_state/low
       --cell sensor_noise/elevated --cell sensor_noise/severe
       --cell driver_aggression/brisk --cell driver_aggression/aggressive)

run_cells() {
    local CAP=14 STALL=0
    while [ "$(count $OUT)" -lt 12 ]; do
        [ "$CAP" -gt 0 ] || { echo "RELAUNCH CAP REACHED $(count $OUT)/12"; return 1; }
        local B=$(count $OUT)
        PYTHONPATH="src:." python3 scripts/run_pil_campaign.py --port "$PORT" \
            --out-json "$OUT" --controller actor --speed-est 0 --seed-offset 100 \
            "${CELLS[@]}" >> "$LOGDIR/board-$NAME.log" 2>&1
        if [ "$(count $OUT)" -le "$B" ]; then
            STALL=$((STALL + 1)); echo "NO PROGRESS ($STALL) at $(count $OUT)/12"
            [ "$STALL" -lt 3 ] || { echo "STALLED"; return 1; }
            local W=0
            while ! ls "$PORT" >/dev/null 2>&1 && [ "$W" -lt 30 ]; do sleep 20; W=$((W + 1)); done
        else STALL=0; fi
        CAP=$((CAP - 1)); sleep 5
    done
    echo "$(date '+%H:%M') $(count $OUT)/12"
}

set_aside() {
    python3 - "$OUT" "$LIMIT" <<'PY'
import json, sys
out, limit = sys.argv[1], int(sys.argv[2])
d = json.load(open(out))
bad = [r for r in d["runs"] if r["dropped_frames"] > limit and r["tracking_rmse_mps"] < 1.0]
if bad:
    side = out.replace(".json", "-disturbed.json")
    json.dump({"port": d["port"], "reason": f"dropped_frames > {limit}; taken again",
               "runs": bad}, open(side, "w"), indent=1)
    d["runs"] = [r for r in d["runs"] if r not in bad]
    json.dump(d, open(out, "w"), indent=1)
print(out, "set aside:", [(r["scenario"], r["level"], r["seed"], r["dropped_frames"]) for r in bad])
PY
}

run_cells && set_aside && run_cells
STATUS=$?

EVPIL_PORT="$PORT" ./scripts/arduino_build.sh --flash -DFAULT_INJECT=0 -DFALLBACK_ENABLED=1 \
    > "$LOGDIR/board-restore-build.log" 2>&1 && echo "normal actor image restored"
git diff --quiet -- firmware/ || echo "WARNING firmware/ dirty at end"
echo "SWEEP BOARD COMPLETE (status $STATUS)"
