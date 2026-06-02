#!/usr/bin/env python3
"""
25Hz 运动播放器 — 启动即播，Ctrl+C 停止
编辑 motions.py 切换运动，不改本文件

用法:
  source install/setup.bash
  ros2 run servo_motion motion_player
"""

import rclpy, math
from rclpy.node import Node
from std_msgs.msg import Int32MultiArray
from servo_motion.motions import CLIPS, DEFAULT_CLIP, deg_to_pos

PUBLISH_HZ = 25
PERIOD_S  = 1.0 / 25   # 40:ms
TIME_MS   = 0           # 表情帧标记 0=走ESP32直通平滑器


class MotionPlayer(Node):
    def __init__(self, clip_name: str = DEFAULT_CLIP):
        super().__init__('motion_player')

        self.cmd_pub = self.create_publisher(Int32MultiArray, 'servo_command', 10)

        self._clip    = CLIPS[clip_name]
        self._elapsed = 0.0
        self._timer   = self.create_timer(PERIOD_S, self._tick)

        self.get_logger().info(
            f'[启动] {clip_name} | {len(self._clip["servos"])}舵机 '
            f'| {self._clip["duration"]}s | {"循环" if self._clip["loop"] else "单次"}'
        )

    def _tick(self):
        duration = self._clip["duration"]
        servos   = self._clip["servos"]

        # 进度: 正弦波 0→1→0→1... 平滑加减速
        if self._clip["loop"]:
            phase = (self._elapsed % duration) / duration
            t = (math.sin(phase * 2 * math.pi - math.pi / 2) + 1) / 2
        else:
            t = self._elapsed / duration
            if t >= 1.0:
                t = 1.0
                self._timer.cancel()

        # 插值 + 发送
        data = []
        for sid, (start_d, end_d) in servos.items():
            angle = start_d + (end_d - start_d) * t
            data.extend([int(sid), deg_to_pos(angle), TIME_MS])

        msg = Int32MultiArray()
        msg.data = data
        self.cmd_pub.publish(msg)

        self._elapsed += PERIOD_S


def main(args=None):
    rclpy.init(args=args)

    # ---- 启动前: 手动模式 + 开扭矩 ----
    import time
    from std_msgs.msg import Int32MultiArray as IMA
    tmp_node = rclpy.create_node('_init')
    pub = tmp_node.create_publisher(IMA, 'servo_command', 10)
    time.sleep(0.2)
    pub.publish(IMA(data=[254, 1, 0]))      # 手动模式
    time.sleep(0.05)
    pub.publish(IMA(data=[253, 254, 1]))    # 全部开扭矩
    time.sleep(0.05)
    tmp_node.destroy_node()

    node = MotionPlayer()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
