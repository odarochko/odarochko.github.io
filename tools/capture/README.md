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
| `nav2_web.rviz` | Nav2's default RViz view, framed on the whole hall and without the right-hand panels. |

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

```bash
R="source /opt/ros/jazzy/setup.bash && cd /tools &&"
WP="3.5,0;3.8,2.6;1,3.2;-2.4,2.6;-2.6,-1.4;0.5,-2.2;3.5,0"

# Gazebo: orbit, follow camera and on-board RGB-D while the Husky drives a loop
tools/sim_up.sh husky
docker exec -d website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints '$WP' --loops 2 --speed 0.6"
docker exec -d website_capture bash -c "$R python3 rig.py camera chase --out /out/chase --mode chase --robot husky --chase 3.2,1.7,2.0 --duration 30 --rate 12"
docker exec -d website_capture bash -c "$R python3 rig.py onboard --out /out/onboard --duration 30"
docker exec website_capture bash -c "$R python3 rig.py camera hero --out /out/hero --mode orbit --orbit 0.5,0.3,12.5,9.5,9.5 --target=0.5,0.0,0 --omega 0.07 --start -2.0 --fov 1.05 --duration 36 --rate 12 --size 1280x720"

# RViz: SLAM tour (then save the map for Nav2)
tools/sim_up.sh husky && tools/rviz_rec.sh xvfb
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /ros2_general && DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 ros2 launch launch/slam.launch.py method:=lidar"
tools/rviz_rec.sh start slam
docker exec website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints '3.5,0;3.8,2.6;1,3.2;-2.4,2.6;-5.5,2.8;-6.8,0.5;-6.6,-2.6;-2.2,-1.9;0.5,-2.2;4,-3.2;7.3,-3.3;8,0.8;4,0.5;0.5,0.3'"
tools/rviz_rec.sh stop
docker exec website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /ros2_general && ros2 run nav2_map_server map_saver_cli -f maps/hall --ros-args -p use_sim_time:=true"

# RViz: Nav2 on the saved map (copy nav2_web.rviz to repo/config/ first)
tools/sim_up.sh husky && tools/rviz_rec.sh xvfb
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /ros2_general && ros2 launch launch/nav2.launch.py map:=hall rviz:=false"
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 rviz2 -d /ros2_general/config/nav2_web.rviz --ros-args -p use_sim_time:=true"
tools/rviz_rec.sh start nav2
docker exec website_capture bash -c "source /opt/ros/jazzy/setup.bash && python3 /tools/nav_goals.py '7.2,-3.3,0;-6.0,3.0,3.14;0.5,0.3,0'"
tools/rviz_rec.sh stop

# RViz: localization, every mode, two laps of a 3 x 2 m rectangle
tools/sim_up.sh husky && tools/rviz_rec.sh xvfb
docker exec -d website_capture bash -c "source /opt/ros/jazzy/setup.bash && cd /ros2_general && DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 ros2 launch launch/localization.launch.py modes:=all"
tools/rviz_rec.sh start localization
docker exec website_capture bash -c "$R python3 rig.py drive --robot husky --waypoints '3,0;3,2;0,2;0,0' --loops 2 --speed 0.5 --tolerance 0.15"
tools/rviz_rec.sh stop
```

Frames become clips with ffmpeg (`-framerate 18 -i out/hero/%05d.png ... -crf 29`), RViz
recordings are cropped to the 3D view and sped up 3–4× (`crop=...,setpts=PTS/4`), and GIFs use
a two-pass palette (`palettegen` / `paletteuse`).

Gotcha: gz-transport's Python `request()` keeps the GIL while it waits, so a subscription callback
in the same process deadlocks it. `rig.py` subscribes from a forked child process instead.
