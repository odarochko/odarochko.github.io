#!/usr/bin/env python3
"""Send Nav2 goals one after another: nav_goals.py "x,y,yaw;x,y,yaw;..." """
import math
import sys

import rclpy
from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult

rclpy.init()
nav = BasicNavigator()
nav.waitUntilNav2Active(localizer='amcl')
for goal in sys.argv[1].split(';'):
    x, y, yaw = (float(v) for v in goal.split(','))
    p = PoseStamped()
    p.header.frame_id = 'map'
    p.header.stamp = nav.get_clock().now().to_msg()
    p.pose.position.x, p.pose.position.y = x, y
    p.pose.orientation.z, p.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    nav.goToPose(p)
    while not nav.isTaskComplete():
        rclpy.spin_once(nav, timeout_sec=0.2)
    print(f'goal {x},{y}: {nav.getResult()}', flush=True)
rclpy.shutdown()
