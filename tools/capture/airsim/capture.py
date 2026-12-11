"""Fly the plane like ros2_general/airsim/fly_plane.py and save every chase-camera frame after arming.

    AIRSIM=/path/to/ros2_general/airsim python capture.py OUT_DIR --seconds 110 (run.sh does this)
Frames are OUT_DIR/<sim time ns>.jpg; flight log lines carry seconds since arming.
"""
import argparse
import math
import os
import queue
import sys
import threading
import time

import cv2

sys.path.insert(0, os.environ['AIRSIM'])
from fly_plane import Plane, mission  # noqa: E402
from projectairsim import Drone, ProjectAirSimClient, World  # noqa: E402
from projectairsim.utils import unpack_image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--seconds', type=float, default=110)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    frames = queue.Queue()
    recording = threading.Event()

    def on_image(_, image):
        if recording.is_set():
            frames.put(image)

    def writer():
        while True:
            image = frames.get()
            if image is None:
                return
            cv2.imwrite(os.path.join(args.out, f'{image["time_stamp"]}.jpg'),
                        unpack_image(image), [cv2.IMWRITE_JPEG_QUALITY, 95])

    w = threading.Thread(target=writer, daemon=True)
    w.start()

    client = ProjectAirSimClient()
    client.connect()
    try:
        plane = Plane('tcp:127.0.0.1:5760')
        world = World(client, 'scene_ardu_plane.jsonc', delay_after_load_sec=2,
                      sim_config_path=os.path.join(HERE, 'sim_config'))
        drone = Drone(client, world, 'rascal')
        client.subscribe(drone.sensors['Chase']['scene_camera'], on_image)
        plane.wait()
        lat, lon = plane.position()
        q = drone.get_ground_truth_kinematics()['pose']['orientation']
        heading = math.degrees(math.atan2(2 * (q['w'] * q['z'] + q['x'] * q['y']),
                                          1 - 2 * (q['y'] ** 2 + q['z'] ** 2))) % 360
        plane.upload(mission(lat, lon, heading, 60, 500, 300, 2, False))
        plane.set_mode('AUTO')
        recording.set()
        plane.arm()
        armed = time.time()
        print('armed', flush=True)
        ground = None
        while time.time() - armed < args.seconds:
            hud = plane.recv('VFR_HUD', timeout=2)
            plane.drain_text()
            if hud:
                ground = hud.alt if ground is None else ground
                k = drone.get_ground_truth_kinematics()
                p = k['pose']['position']
                print(f't {time.time() - armed:5.1f}  sim {k.get("time_stamp")}  height {hud.alt - ground:5.1f}  '
                      f'speed {hud.groundspeed:4.1f}  heading {hud.heading:3d}  '
                      f'xyz ({p["x"]:.0f}, {p["y"]:.0f}, {p["z"]:.0f})  queued {frames.qsize()}',
                      flush=True)
            time.sleep(1)
    finally:
        recording.clear()
        client.disconnect()
        frames.put(None)
        w.join()
        print(f'{len(os.listdir(args.out))} frames', flush=True)


if __name__ == '__main__':
    main()
