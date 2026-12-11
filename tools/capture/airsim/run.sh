#!/usr/bin/env bash
# ros2_general/airsim/fly.sh, offscreen, with capture.py in place of fly_plane.py:
#   AIRSIM=/path/to/ros2_general/airsim ./run.sh OUT_DIR --seconds 110
set -euo pipefail
S=$(cd "$(dirname "$0")" && pwd)
cd "${AIRSIM:?set AIRSIM to ros2_general/airsim}"
ENV=LandscapeMountains
LAUNCHER=$(ls envs/$ENV/*/$ENV.sh | head -1)
HOME_ARG=$(.venv/bin/python - <<'PY'
import commentjson
h = commentjson.loads(open('sim_config/scene_ardu_plane.jsonc').read())['home-geo-point']
print(f"{h['latitude']},{h['longitude']},{h['altitude']},0")
PY
)
listening() { (exec 3<>/dev/tcp/127.0.0.1/8990) 2>/dev/null; }
listening && { echo "environment already running"; exit 1; }
UE_PID=
cleanup() {
    if [ -n "$UE_PID" ]; then
        kill -- -"$UE_PID" 2>/dev/null || true
        for _ in $(seq 10); do kill -0 -- -"$UE_PID" 2>/dev/null || break; sleep 0.5; done
        kill -9 -- -"$UE_PID" 2>/dev/null || true
    fi
    docker rm -f airsim-arduplane >/dev/null 2>&1 || true
}
trap cleanup EXIT
setsid "$LAUNCHER" -windowed -ResX=1280 -ResY=720 -RenderOffScreen > /tmp/airsim-capture.log 2>&1 &
UE_PID=$!
for _ in $(seq 120); do listening && break; sleep 1; done
listening || { echo "env did not start"; exit 1; }
docker rm -f airsim-arduplane >/dev/null 2>&1 || true
docker run -d --rm --name airsim-arduplane --network host -w /tmp \
    -v "$PWD/ardupilot:/airsim/ardupilot:ro" ros2-general-ardupilot:plane \
    /ardupilot/build/sitl/bin/arduplane --model airsim --speedup 1 -I0 \
        --home "$HOME_ARG" --serial0 tcp:0 \
        --sim-address 127.0.0.1 --sim-port-in 9003 --sim-port-out 9002 \
        --defaults /ardupilot/Tools/autotest/default_params/plane-jsbsim.parm,/airsim/ardupilot/airsim-plane.parm \
    >/dev/null
AIRSIM=$PWD .venv/bin/python $S/capture.py "$@"
