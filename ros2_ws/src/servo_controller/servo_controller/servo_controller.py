#!/usr/bin/env python3
"""
DS-S009 Servo Controller — ROS2 control node
Communicates with ESP32-P4 via micro-ROS.

Usage:
  # Terminal 1 — start the controller (it spins, waiting for service calls):
  source /opt/ros/humble/setup.bash
  source install/setup.bash   # if rebuilt
  ros2 run servo_controller servo_controller

  # Terminal 2 — send commands via services:
  ros2 service call /set_position servo_msgs/srv/SetPosition "{id: 1, position: 1500, time_ms: 500}"
  ros2 service call /set_torque servo_msgs/srv/SetTorque "{id: 1, enable: true}"
  ros2 service call /ping servo_msgs/srv/Ping "{id: 1}"
  ros2 service call /emergency_stop servo_msgs/srv/EmergencyStop "{recover: false}"
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32MultiArray
from servo_msgs.srv import SetPosition, SetTorque, Ping, EmergencyStop, SyncWrite

FIELDS_PER_SERVO = 8  # id, pos, speed, volt, temp, current, load, status


class ServoController(Node):
    def __init__(self):
        super().__init__('servo_controller')

        # Subscribe to servo state (ESP32 -> host)
        self.state_sub = self.create_subscription(
            Int32MultiArray,
            'servo_state',
            self.state_callback,
            10
        )

        # Publish servo commands (host -> ESP32) — internal, not for direct CLI use
        self.cmd_pub = self.create_publisher(
            Int32MultiArray,
            'servo_command',
            10
        )

        # ===== Service servers — the spin+execute interface =====
        self.create_service(SetPosition,   'set_position',    self.srv_set_position)
        self.create_service(SetTorque,     'set_torque',      self.srv_set_torque)
        self.create_service(Ping,          'ping',            self.srv_ping)
        self.create_service(EmergencyStop, 'emergency_stop',  self.srv_emergency_stop)
        self.create_service(SyncWrite,     'sync_write',      self.srv_sync_write)

        self.get_logger().info('舵机控制器就绪 — 通过 ros2 service call 发送指令')

    # ===== 状态字节解码 =====

    @staticmethod
    def _status_text(status):
        if status == 0:
            return '正常'
        bits = []
        if status & 0x10: bits.append('堵转')
        if status & 0x08: bits.append('过流')
        if status & 0x04: bits.append('过热')
        if status & 0x02: bits.append('过压')
        if status & 0x01: bits.append('欠压')
        return '+'.join(bits) if bits else f'0x{status:02X}'

    # ===== 状态回调 — 只打印温度和应答包状态 =====

    def state_callback(self, msg: Int32MultiArray):
        data = msg.data
        if not data:
            return

        for i in range(0, len(data), FIELDS_PER_SERVO):
            if i + 7 >= len(data):
                break
            sid    = data[i]
            temp   = data[i + 4]    # 0x3F 寄存器: 温度 (°C)
            status = data[i + 7]    # 应答包状态字节

            st_text = self._status_text(status)
            self.get_logger().info(
                f'舵机{sid} | 温度: {temp}°C | 状态: [{st_text}]'
            )

    # ===== Service 回调 — 每个 ros2 service call 对应一个 =====

    def srv_set_position(self, request, response):
        """Service: 设置舵机位置"""
        msg = Int32MultiArray()
        msg.data = [int(request.id), int(request.position), int(request.time_ms)]
        self.cmd_pub.publish(msg)
        response.success = True
        self.get_logger().info(
            f'[指令] 舵机{request.id} → 位置{request.position}, {request.time_ms}ms'
        )
        return response

    def srv_set_torque(self, request, response):
        """Service: 扭矩开关"""
        msg = Int32MultiArray()
        msg.data = [253, int(request.id), 1 if request.enable else 0]
        self.cmd_pub.publish(msg)
        response.success = True
        action = '开启' if request.enable else '关闭'
        if request.id == 254:
            response.message = f'全部舵机 扭矩{action}'
        else:
            response.message = f'舵机{request.id} 扭矩{action}'
        self.get_logger().info(f'[指令] {response.message}')
        return response

    def srv_ping(self, request, response):
        """Service: Ping 检测舵机在线"""
        msg = Int32MultiArray()
        msg.data = [255, int(request.id), 0]
        self.cmd_pub.publish(msg)
        response.success = True
        response.status = 0
        self.get_logger().info(f'[指令] Ping 舵机{request.id}')
        return response

    def srv_emergency_stop(self, request, response):
        """Service: 急停/恢复"""
        msg = Int32MultiArray()
        if request.recover:
            msg.data = [253, 254, 1]
            self.get_logger().info('[指令] 急停恢复 — 全部舵机扭矩开启')
        else:
            msg.data = [253, 254, 0]
            self.get_logger().info('[指令] 紧急急停 — 全部舵机扭矩关闭')
        self.cmd_pub.publish(msg)
        response.success = True
        return response

    def srv_sync_write(self, request, response):
        """Service: 同步写入多个舵机"""
        data = []
        n = min(len(request.ids), len(request.positions), len(request.times_ms))
        for i in range(n):
            data.extend([int(request.ids[i]), int(request.positions[i]),
                         int(request.times_ms[i])])
        msg = Int32MultiArray()
        msg.data = data
        self.cmd_pub.publish(msg)
        response.success = True
        self.get_logger().info(f'[指令] 同步写入 {n} 个舵机')
        return response

    # ===== 便捷方法（Python 脚本调用，非 ros2 service call） =====

    def set_position(self, servo_id: int, position: int, time_ms: int = 500):
        msg = Int32MultiArray()
        msg.data = [int(servo_id), int(position), int(time_ms)]
        self.cmd_pub.publish(msg)

    def set_torque(self, servo_id: int, enable: bool):
        msg = Int32MultiArray()
        msg.data = [253, int(servo_id), 1 if enable else 0]
        self.cmd_pub.publish(msg)

    def set_mode(self, manual: bool):
        msg = Int32MultiArray()
        msg.data = [254, 1 if manual else 0, 0]
        self.cmd_pub.publish(msg)

    def emergency_stop(self):
        msg = Int32MultiArray()
        msg.data = [253, 254, 0]
        self.cmd_pub.publish(msg)

    def emergency_recover(self):
        msg = Int32MultiArray()
        msg.data = [253, 254, 1]
        self.cmd_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = ServoController()
    try:
        rclpy.spin(node)  # ← 阻塞等待 service 调用
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
