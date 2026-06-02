#!/usr/bin/env python3
"""
舵机状态查询工具
用法:
  python query_servo.py 1          # 查询舵机1
  python query_servo.py 1 2 3 4    # 查询多个舵机
"""

import sys
import time
import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32MultiArray

FIELDS = 8  # id, pos, speed, volt, temp, current, load, status

HEADER = (
    "┌────────┬──────────┬──────────┬────────┬────────┬──────────┬──────────┬──────────┐\n"
    "│  舵机ID │    位置   │    速度   │  电压   │  温度   │   电流    │   负载    │   状态   │\n"
    "├────────┼──────────┼──────────┼────────┼────────┼──────────┼──────────┼──────────┤"
)

FOOTER = (
    "└────────┴──────────┴──────────┴────────┴────────┴──────────┴──────────┴──────────┘"
)


class QueryTool(Node):
    def __init__(self, servo_ids):
        super().__init__('query_servo_tool')
        self.servo_ids = set(servo_ids)
        self.results = {}
        self.done = False

        self.cmd_pub = self.create_publisher(Int32MultiArray, 'servo_command', 10)
        self.state_sub = self.create_subscription(
            Int32MultiArray, 'servo_state', self.state_callback, 10)

        self.timer = self.create_timer(0.3, self.send_queries)

    def send_queries(self):
        self.timer.cancel()
        for sid in self.servo_ids:
            msg = Int32MultiArray()
            msg.data = [251, int(sid), 0]
            self.cmd_pub.publish(msg)
        self.shutdown_timer = self.create_timer(2.0, self.on_timeout)

    def state_callback(self, msg: Int32MultiArray):
        data = msg.data
        for i in range(0, len(data), FIELDS):
            if i + 7 >= len(data):
                break
            sid = data[i]
            if sid in self.servo_ids:
                self.results[sid] = {
                    'pos': data[i + 1], 'spd': data[i + 2],
                    'volt': data[i + 3], 'temp': data[i + 4],
                    'cur': data[i + 5], 'load': data[i + 6],
                    'status': data[i + 7],
                }

    def on_timeout(self):
        self.done = True

    def print_results(self):
        print(HEADER)
        for sid in sorted(self.results.keys()):
            r = self.results[sid]
            st = r['status']
            if st == 0:
                st_str = '\033[32m正常\033[0m'
            else:
                bits = []
                if st & 0x10: bits.append('堵转')
                if st & 0x08: bits.append('过流')
                if st & 0x04: bits.append('过热')
                if st & 0x02: bits.append('过压')
                if st & 0x01: bits.append('欠压')
                st_str = '\033[31m' + '+'.join(bits) + '\033[0m'

            cur_str = f'\033[33m{r["cur"]} mA\033[0m' if r['cur'] <= 0 else f'{r["cur"]} mA'
            volt_str = f'{r["volt"] / 10:.1f} V'

            print(
                f"│  {sid:>4}  │  {r['pos']:>6}  │  {r['spd']:>6}  │ "
                f"{volt_str:>6} │  {r['temp']:>3}℃  │ "
                f"{cur_str:>8} │  {r['load']:>6}  │ {st_str:>22} │"
            )
        print(FOOTER)


def main():
    rclpy.init()
    if len(sys.argv) < 2:
        print('用法: python query_servo.py <舵机ID> [舵机ID ...]')
        sys.exit(1)

    ids = [int(a) for a in sys.argv[1:]]
    node = QueryTool(ids)

    start = time.time()
    while rclpy.ok() and not node.done and time.time() - start < 3:
        rclpy.spin_once(node, timeout_sec=0.1)

    node.print_results()
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
