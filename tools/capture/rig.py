#!/usr/bin/env python3
"""Capture helpers that talk to a running Gazebo (gz-transport), for the website's media.

  rig.py camera NAME --out DIR --mode orbit|static|chase|dolly [...] --duration S
      Spawns a gravity-free camera model, moves it every few ms (set_pose) and saves its frames.
  rig.py drive --robot MODEL --waypoints "x,y;x,y;..." [--loops N] [--speed V]
      Drives the robot's /cmd_vel through waypoints using its true pose.
  rig.py spawn --file SDF --name NAME --pose x,y,yaw
"""
import argparse
import math
import multiprocessing as mp
import os
import sys
import time

import cv2
import numpy as np
from gz.msgs10.boolean_pb2 import Boolean
from gz.msgs10.clock_pb2 import Clock
from gz.msgs10.image_pb2 import Image
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.entity_factory_pb2 import EntityFactory
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.twist_pb2 import Twist
from gz.transport13 import Node

WORLD = os.environ.get('WORLD', 'hall')
# gz-transport's Python request() holds the GIL while waiting for the reply, so a subscription
# callback in the same process deadlocks it: subscriptions live in a child process instead.
ctx = mp.get_context('fork')  # before any gz Node exists in this process
CLOCK = ctx.Value('d', -1.0)
ROBOT = ctx.Array('d', [math.nan] * 4)       # x, y, z, yaw of the watched model
RECORDING = ctx.Value('b', False)
SAVED = ctx.Value('i', 0)
node = None


def listener(world, robot, image_topic, out, clock, pose, recording, saved):
    n = Node()

    def on_clock(msg):
        clock.value = msg.sim.sec + msg.sim.nsec * 1e-9

    def on_poses(msg):
        for p in msg.pose:
            if p.name == robot:
                q = p.orientation
                pose[:] = [p.position.x, p.position.y, p.position.z,
                           math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))]

    def on_image(msg):
        if recording.value:
            img = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, 3)
            cv2.imwrite(os.path.join(out, f'{saved.value:05d}.png'), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
            saved.value += 1

    n.subscribe(Clock, f'/world/{world}/clock', on_clock)
    n.subscribe(Pose_V, f'/world/{world}/dynamic_pose/info', on_poses)
    if image_topic:
        n.subscribe(Image, image_topic, on_image)
    while True:
        time.sleep(1)


def start(robot='', image_topic='', out=''):
    global node
    p = ctx.Process(target=listener, daemon=True,
                    args=(WORLD, robot, image_topic, out, CLOCK, ROBOT, RECORDING, SAVED))
    p.start()
    node = Node()
    return p


def sim_time():
    while CLOCK.value < 0:
        time.sleep(0.01)
    return CLOCK.value


def robot_pose():
    while math.isnan(ROBOT[0]):
        time.sleep(0.01)
    return tuple(ROBOT[:])


def quat(roll, pitch, yaw):
    cr, sr = math.cos(roll / 2), math.sin(roll / 2)
    cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
    cy, sy = math.cos(yaw / 2), math.sin(yaw / 2)
    return (cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy)


def look_at(eye, target):
    dx, dy, dz = (t - e for t, e in zip(target, eye))
    return math.atan2(-dz, math.hypot(dx, dy)), math.atan2(dy, dx)


def set_pose(name, xyz, pitch, yaw):
    req = Pose()
    req.name = name
    req.position.x, req.position.y, req.position.z = xyz
    w, x, y, z = quat(0, pitch, yaw)
    req.orientation.w, req.orientation.x, req.orientation.y, req.orientation.z = w, x, y, z
    ok, _ = node.request(f'/world/{WORLD}/set_pose', req, Pose, Boolean, 1000)
    return ok


def spawn_sdf(sdf=None, filename=None, name='', xyz=(0, 0, 0), yaw=0.0):
    req = EntityFactory()
    if sdf:
        req.sdf = sdf
    else:
        req.sdf_filename = filename
    req.name = name
    req.allow_renaming = False
    req.pose.position.x, req.pose.position.y, req.pose.position.z = xyz
    w, x, y, z = quat(0, 0, yaw)
    req.pose.orientation.w, req.pose.orientation.x = w, x
    req.pose.orientation.y, req.pose.orientation.z = y, z
    ok, rep = node.request(f'/world/{WORLD}/create', req, EntityFactory, Boolean, 30000)
    return ok and rep.data


CAMERA_SDF = '''<?xml version="1.0"?>
<sdf version="1.9"><model name="{name}">
  <link name="link">
    <gravity>false</gravity>
    <inertial><mass>0.1</mass><inertia><ixx>0.001</ixx><iyy>0.001</iyy><izz>0.001</izz>
      <ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia></inertial>
    <sensor name="cam" type="camera">
      <always_on>1</always_on>
      <update_rate>{rate}</update_rate>
      <topic>{topic}</topic>
      <camera>
        <horizontal_fov>{fov}</horizontal_fov>
        <image><width>{w}</width><height>{h}</height><format>R8G8B8</format></image>
        <clip><near>0.05</near><far>200</far></clip>
      </camera>
    </sensor>
  </link>
</model></sdf>'''


def floats(text):
    return [float(v) for v in text.split(',')]


def camera(args):
    topic = f'/website/{args.name}/image'
    os.makedirs(args.out, exist_ok=True)
    start(args.robot if args.mode == 'chase' else '', topic, args.out)
    pose_fn = make_path(args)
    sim_time()
    eye, pitch, yaw = pose_fn(0.0)
    if not spawn_sdf(CAMERA_SDF.format(name=args.name, topic=topic, rate=args.rate, fov=args.fov,
                                       w=args.size[0], h=args.size[1]),
                     name=args.name, xyz=eye):
        sys.exit('camera spawn failed')
    end_settle = sim_time() + args.settle
    while sim_time() < end_settle:
        set_pose(args.name, *pose_fn(0.0))
        time.sleep(0.02)
    RECORDING.value = True
    t0 = sim_time()
    calls = fails = 0
    while (now := sim_time()) - t0 < args.duration:
        calls += 1
        fails += not set_pose(args.name, *pose_fn(now - t0))
        time.sleep(0.005)
    print(f'set_pose: {calls} calls, {fails} failed')
    RECORDING.value = False
    time.sleep(0.5)
    print(f'{args.name}: {SAVED.value} frames in {args.out}')


def onboard(args):
    """Robot's RGB and depth images side by side (depth coloured, 0..max_depth m)."""
    os.makedirs(args.out, exist_ok=True)
    n = Node()
    latest = {}
    count = [0]
    t_end = [None]

    def on_depth(msg):
        d = np.frombuffer(msg.data, np.float32).reshape(msg.height, msg.width)
        latest['depth'] = d

    def on_rgb(msg):
        if 'depth' not in latest or count[0] < 0:
            return
        rgb = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, 3)
        d = np.nan_to_num(latest['depth'], nan=args.max_depth, posinf=args.max_depth)
        d8 = (255 * (1 - np.clip(d / args.max_depth, 0, 1))).astype(np.uint8)
        col = cv2.applyColorMap(d8, cv2.COLORMAP_TURBO)
        frame = np.hstack([cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), col])
        cv2.imwrite(os.path.join(args.out, f'{count[0]:05d}.png'), frame)
        count[0] += 1

    n.subscribe(Image, '/sensors/camera/depth_image', on_depth)
    n.subscribe(Image, '/sensors/camera/image', on_rgb)
    time.sleep(args.duration)
    c = count[0]
    count[0] = -1
    print(f'onboard: {c} frames in {args.out}')


def make_path(args):
    target = floats(args.target) if args.target else None
    if args.mode == 'static':
        eye = floats(args.eye)
        return lambda t: (eye, *look_at(eye, target))
    if args.mode == 'orbit':
        cx, cy, rx, ry, z = floats(args.orbit)

        def orbit(t):
            a = args.start + args.omega * t
            eye = (cx + rx * math.cos(a), cy + ry * math.sin(a), z)
            return (eye, *look_at(eye, target))
        return orbit
    if args.mode == 'dolly':
        a, b = floats(args.eye), floats(args.eye2)
        ta, tb = target, floats(args.target2) if args.target2 else target

        def dolly(t):
            s = min(1.0, t / args.duration)
            s = s * s * (3 - 2 * s)
            eye = [p + (q - p) * s for p, q in zip(a, b)]
            tgt = [p + (q - p) * s for p, q in zip(ta, tb)]
            return (eye, *look_at(eye, tgt))
        return dolly
    if args.mode == 'chase':
        back, up, ahead = floats(args.chase)
        smooth = {'yaw': None}

        def chase(t):
            x, y, z, ryaw = robot_pose()
            if smooth['yaw'] is None:
                smooth['yaw'] = ryaw
            d = math.atan2(math.sin(ryaw - smooth['yaw']), math.cos(ryaw - smooth['yaw']))
            smooth['yaw'] += 0.04 * d
            sy = smooth['yaw'] + args.start
            eye = (x - back * math.cos(sy), y - back * math.sin(sy), z + up)
            tgt = (x + ahead * math.cos(sy), y + ahead * math.sin(sy), z + 0.3)
            return (eye, *look_at(eye, tgt))
        return chase
    raise SystemExit(f'unknown mode {args.mode}')


def drive(args):
    start(args.robot)
    pub = node.advertise(args.topic, Twist)
    wps = [tuple(floats(p)) for p in args.waypoints.split(';')]
    robot_pose()
    msg = Twist()
    for _ in range(args.loops):
        for wx, wy in wps:
            while True:
                x, y, _, yaw = robot_pose()
                dist = math.hypot(wx - x, wy - y)
                if dist < args.tolerance:
                    break
                err = math.atan2(wy - y, wx - x) - yaw
                err = math.atan2(math.sin(err), math.cos(err))
                msg.angular.z = max(-args.turn, min(args.turn, 2.0 * err))
                msg.linear.x = args.speed * max(0.0, math.cos(err)) ** 3 if abs(err) < 0.8 else 0.0
                msg.linear.x = min(msg.linear.x, 0.6 * dist + 0.1)
                pub.publish(msg)
                time.sleep(0.05)
            print(f'reached {wx:.1f},{wy:.1f}', flush=True)
    msg.linear.x = msg.angular.z = 0.0
    for _ in range(10):
        pub.publish(msg)
        time.sleep(0.05)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('camera')
    c.add_argument('name')
    c.add_argument('--out', required=True)
    c.add_argument('--mode', default='static')
    c.add_argument('--eye')
    c.add_argument('--eye2')
    c.add_argument('--target')
    c.add_argument('--target2')
    c.add_argument('--orbit', help='cx,cy,rx,ry,z')
    c.add_argument('--omega', type=float, default=0.1)
    c.add_argument('--start', type=float, default=0.0)
    c.add_argument('--chase', default='3.0,1.6,1.5', help='back,up,ahead')
    c.add_argument('--robot', default='husky')
    c.add_argument('--rate', type=float, default=10)
    c.add_argument('--fov', type=float, default=1.1)
    c.add_argument('--size', type=lambda s: [int(v) for v in s.split('x')], default=[960, 540])
    c.add_argument('--duration', type=float, default=10)
    c.add_argument('--settle', type=float, default=1.0)
    d = sub.add_parser('drive')
    d.add_argument('--robot', default='husky')
    d.add_argument('--topic', default='/cmd_vel')
    d.add_argument('--waypoints', required=True)
    d.add_argument('--loops', type=int, default=1)
    d.add_argument('--speed', type=float, default=0.5)
    d.add_argument('--turn', type=float, default=0.8)
    d.add_argument('--tolerance', type=float, default=0.3)
    o = sub.add_parser('onboard')
    o.add_argument('--out', required=True)
    o.add_argument('--duration', type=float, default=10)
    o.add_argument('--max-depth', type=float, default=8.0)
    s = sub.add_parser('spawn')
    s.add_argument('--file', required=True)
    s.add_argument('--name', required=True)
    s.add_argument('--pose', default='0,0,0')
    args = ap.parse_args()
    if args.cmd == 'camera':
        camera(args)
    elif args.cmd == 'onboard':
        onboard(args)
    elif args.cmd == 'drive':
        drive(args)
    else:
        start()
        x, y, yaw = floats(args.pose)
        print('spawned' if spawn_sdf(filename=args.file, name=args.name, xyz=(x, y, 0), yaw=yaw)
              else 'spawn FAILED')


if __name__ == '__main__':
    main()

