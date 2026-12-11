# Recording the simulation media

The Gazebo and RViz clips in `assets/` were recorded headless from
[ros2_general](https://github.com/odarochko/ros2_general), in a throwaway container started from its
`ros2-general-gazebo:robots` image. Nothing ran on the desktop or in the project's own container.

| File | What it does |
|---|---|
| `rig.py` | Talks to Gazebo over gz-transport. `camera` spawns a camera model and moves it (orbit, static, dolly, chase a robot) while saving frames; `onboard` saves the robot's RGB and depth side by side; `drive` follows waypoints on `/cmd_vel` using the true pose; `spawn` adds a robot. |
| `sim_up.sh` | Restarts the capture container and starts `sim.launch.py` with `--headless-rendering`. |
| `rviz_rec.sh` | Starts Xvfb, finds the RViz window, and records it with ffmpeg (`start` / `stop` / `shot`). |
| `nav_goals.py` | Sends Nav2 goals one after another (`nav2_simple_commander`). |
| `nav2_web.rviz` | Nav2's default RViz view, framed on the whole depot (scale 32) and without the right-hand panels. |
| `slam_web.rviz` | ros2_general's `config/slam.rviz`, framed on the whole depot (scale 30). |
| `airsim/` | The plane shot in Project AirSim: `run.sh` starts the environment offscreen and ArduPlane like ros2_general's `airsim/fly.sh`, and `capture.py` flies the same mission while saving every chase-camera frame. `sim_config/` is the scene with the chase camera moved closer. |

## Container

Use a ROS domain and Gazebo partition that nothing else on the machine uses, or the topics of two
simulations will mix (`/clock` jumps back in time, TF is cleared).

```bash
S=$PWD   # a folder with repo/ (a copy of ros2_general), out/ and tools/ (this folder)
docker run -d --name website_capture --network host --ipc host --runtime nvidia \
  -e NVIDIA_VISIBLE_DEVICES=all -e NVIDIA_DRIVER_CAPABILITIES=all \
  -e ROS_DOMAIN_ID=89 -e GZ_PARTITION=website_capture_89 \
  -v $S/repo:/ros2_general -v $S/out:/out -v $S/tools:/tools \
  -v ros2_general_gz_fuel_cache:/root/.gz/fuel \
  ros2-general-gazebo:robots sleep infinity
docker exec website_capture bash -c "apt-get update && apt-get install -y xvfb ffmpeg x11-utils"
```

## Shots

`tools/sim_up.sh` takes the world from `WORLD` (a file in `repo/worlds/`); `rig.py` needs the same
`WORLD` to find Gazebo's services. A waypoint list or pose that starts with a minus sign needs `=`
(`--waypoints='-6,0;...'`).

```bash
R="source /opt/ros/jazzy/setup.bash && cd /tools && export WORLD=depot &&"

# Warehouse (depot): on-board RGB-D through the rack aisles, the hero dolly, a still
WORLD=depot tools/sim_up.sh husky
docker exec -d website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints '0.3,-0.85;3.95,-0.85;3.95,6.3;11.5,6.3' --speed 0.6"
docker exec website_capture bash -c "$R python3 rig.py onboard --out /out/onboard --duration 40"     # clip: frames 60-250
WORLD=depot tools/sim_up.sh husky
docker exec -d website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints='-3,-1.8;-9.5,-1.8;-9.5,2.2;-3,2.2;-3,-1.8' --loops 3 --speed 0.6"
docker exec website_capture bash -c "$R python3 rig.py camera hero_depot --out /out/hero_depot --mode dolly --eye=-14.3,-0.6,3.4 --eye2=-8.5,-0.6,2.4 --target=0,0.6,0.6 --target2=1.5,0.6,0.5 --fov 1.15 --duration 8 --rate 12 --size 1280x720"
docker exec website_capture bash -c "$R python3 rig.py camera still_depot --out /out/still_depot --eye=-14.3,-1.5,3.0 --target=3,2.2,0.9 --fov 1.15 --duration 0.5 --size 1600x900"

# Robot lineup (depot): the Husky from the launch, the others spawned
WORLD=depot tools/sim_up.sh husky x:=-5 y:=-0.15 yaw:=2.75
docker exec website_capture bash -c "$R python3 rig.py spawn --file /ros2_general/robots/turtlebot3.sdf --name turtlebot3 --pose=-5.2,2.05,2.75"
docker exec website_capture bash -c "$R python3 rig.py spawn --file /ros2_general/robots/jackal.sdf --name jackal --pose=-5.1,1.1,2.75"
docker exec website_capture bash -c "$R python3 rig.py spawn --file /ros2_general/robots/simple_ugv.sdf --name simple_ugv --pose=-3.9,-1.85,2.75"
docker exec website_capture bash -c "$R python3 rig.py camera lineup --out /out/lineup --eye=-12.2,0.35,1.75 --target=-4.7,0.1,0.3 --fov 0.78 --duration 0.5 --size 1600x900"   # crop 80,60 1440x810

# Forest: still, then follow camera and the hero dolly while the Husky leaves the clearing
R="source /opt/ros/jazzy/setup.bash && cd /tools && export WORLD=forest &&"
WORLD=forest tools/sim_up.sh husky
docker exec website_capture bash -c "$R python3 rig.py camera still_forest --out /out/still_forest --eye=-4.5,-3.2,1.7 --target=2.5,2.5,1.0 --fov 1.15 --duration 0.5 --settle 2 --size 1600x900"
docker exec -d website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints '3,-2;9,-5;13,-9;5,-11;-2,-11' --speed 0.6"
docker exec website_capture bash -c "$R python3 rig.py camera chase --out /out/chase --mode chase --robot husky --chase 3.4,1.8,2.0 --duration 32 --rate 12 --size 1280x720"
WORLD=forest tools/sim_up.sh husky
docker exec -d website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints '3,-2;9,-5;13,-9' --speed 0.6"
docker exec website_capture bash -c "$R python3 rig.py camera hero_forest --out /out/hero_forest --mode dolly --eye=3.6,-8.0,1.5 --eye2=5.0,-8.3,1.6 --target=1.2,-1.0,1.0 --target2=4.6,-2.9,0.9 --fov 1.2 --duration 8 --settle 0.5 --rate 12 --size 1280x720"

# Office: still, then an orbit from above (the ceiling is drawn only from below)
R="source /opt/ros/jazzy/setup.bash && cd /tools && export WORLD=open_office &&"
WORLD=open_office tools/sim_up.sh husky
docker exec website_capture bash -c "$R python3 rig.py camera still_office --out /out/still_office --eye=-1.2,-0.6,1.55 --target=-8,-4.2,0.6 --fov 1.2 --duration 0.5 --settle 2 --size 1600x900"
docker exec -d website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints '2.2,-1.2;2.2,2.6;-2.2,2.6;-2.2,-1.2;2.2,-1.2' --loops 3 --speed 0.6"
docker exec website_capture bash -c "$R python3 rig.py camera hero_office --out /out/hero_office --mode orbit --orbit=0,0,12.5,9.5,9.5 --target=0,0.3,0 --omega 0.08 --start -1.95 --fov 1.05 --duration 8 --rate 12 --size 1280x720"

# Town (small_city, made first with: python3 worlds/make_worlds.py small_city)
R="source /opt/ros/jazzy/setup.bash && cd /tools && export WORLD=small_city &&"
WORLD=small_city tools/sim_up.sh husky
docker exec website_capture bash -c "$R python3 rig.py camera still_city --out /out/still_city --eye=40,-95,70 --target=40,0,0 --fov 1.2 --duration 0.5 --settle 2 --size 1600x900"
docker exec -d website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints '36,0' --speed 0.7"
docker exec website_capture bash -c "$R python3 rig.py camera hero_city --out /out/hero_city --mode dolly --eye=-4.5,-5.4,2.4 --eye2=2.5,-5.4,2.6 --target=1.2,0.5,0.6 --target2=6.8,0.5,0.6 --fov 1.2 --duration 8 --settle 0.3 --rate 12 --size 1280x720"

# RViz: SLAM tour of the depot, then save the map for Nav2
R="source /opt/ros/jazzy/setup.bash && cd /tools && export WORLD=depot &&"
WORLD=depot tools/sim_up.sh husky && tools/rviz_rec.sh xvfb
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /ros2_general && ros2 launch launch/slam.launch.py method:=lidar rviz:=false"
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 rviz2 -d /tools/slam_web.rviz --ros-args -p use_sim_time:=true"
tools/rviz_rec.sh start slam
docker exec website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints='-6,0;-12,4.5;-12,-5.5;-3,-6.6;13.4,-6.6;13.4,-0.85;11.5,-0.85;11.5,6.3;3.95,6.3;3.95,-0.85;0.3,-0.85;0,0' --speed 0.6"
tools/rviz_rec.sh stop
docker exec website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /ros2_general && ros2 run nav2_map_server map_saver_cli -f maps/depot --ros-args -p use_sim_time:=true"

# RViz: Nav2 on the saved depot map
WORLD=depot tools/sim_up.sh husky && tools/rviz_rec.sh xvfb
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /ros2_general && ros2 launch launch/nav2.launch.py map:=depot rviz:=false"
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 rviz2 -d /tools/nav2_web.rviz --ros-args -p use_sim_time:=true"
tools/rviz_rec.sh start nav2
docker exec website_capture bash -c "source /opt/ros/jazzy/setup.bash && python3 /tools/nav_goals.py '12.0,5.6,1.57;-12.0,-5.0,3.14;0.0,0.0,0.0'"
tools/rviz_rec.sh stop

# RViz: localization, every mode, two laps of a 3 x 2 m rectangle (in the test hall)
WORLD=hall tools/sim_up.sh husky && tools/rviz_rec.sh xvfb
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /ros2_general && DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 ros2 launch launch/localization.launch.py modes:=all"
tools/rviz_rec.sh start localization
docker exec website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /tools && export WORLD=hall && python3 rig.py drive --robot husky --waypoints '3,0;3,2;0,2;0,0' --loops 2 --speed 0.5 --tolerance 0.15"
tools/rviz_rec.sh stop
```

## Plane (Project AirSim)

Needs ros2_general's `airsim/` set up (`./setup.sh`), and nothing else using ports 8989/8990 or 5760.
The chase camera in `airsim/sim_config/` sits 5.5 m behind and 1.3 m above the plane, pitched 8°
down, with a 75° field of view, and captures every 56 ms of sim time (frames come out 60–64 ms apart).
Frames are named by sim time in nanoseconds.

```bash
AIRSIM=/path/to/ros2_general/airsim tools/airsim/run.sh out/plane --seconds 110
```

The hero uses sim time 57.4–63.5 s (100 frames): the first turn of the circuit, banking over the
hills with the sea opening up behind. Played at 18 fps, that is about 1.1× real time.
It was spliced into the earlier four-world hero (whose shot frames were not kept): that video's frames
1–52 (forest), the plane, then its frames 64–263 (depot onwards), with new cross-fades.

## Assembling

The hero is the four `hero_*` shots and the plane shot at 18 fps, in the order forest, plane, depot,
office, city, joined with 0.6 s cross-fades (`xfade=transition=fade`). Frames become clips with ffmpeg (`-framerate 18 -i out/hero/%05d.png ... -crf 29`), RViz
recordings are cropped to the 3D view and sped up 4–5× (`crop=...,setpts=PTS/5`), and GIFs use
a two-pass palette (`palettegen` / `paletteuse`).

Gotcha: gz-transport's Python `request()` keeps the GIL while it waits, so a subscription callback
in the same process deadlocks it. `rig.py` subscribes from a forked child process instead.
