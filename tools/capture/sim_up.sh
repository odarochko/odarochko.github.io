#!/usr/bin/env bash
# [WORLD=name] sim_up.sh ROBOT [extra launch args] : fresh headless sim in the capture container (log: /out/sim.log)
docker restart -t 1 website_capture >/dev/null    # kills every process: a clean slate
docker exec website_capture chown -R 1000:1000 /out
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /ros2_general && \
  exec ros2 launch launch/sim.launch.py robot:=$1 world:=${WORLD:-hall} gz_args:='-s --headless-rendering' ${*:2} > /out/sim.log 2>&1"
for i in $(seq 300); do
  sleep 1
  docker exec website_capture bash -c "source /opt/ros/jazzy/setup.bash; gz model --list 2>/dev/null" | grep -q -- "- $1\$" && { echo "sim up ($1) after ${i}s"; exit 0; }
done
echo "sim did not come up"; docker exec website_capture tail -30 /out/sim.log; exit 1
