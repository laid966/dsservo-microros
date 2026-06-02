#!/bin/bash
# ============================================================
#  WSL Ubuntu 22.04 — micro-ROS 上位机配置脚本
#  用法: bash host_setup.sh
# ============================================================

set -e

echo "========================================="
echo " micro-ROS Host Setup (WSL Ubuntu 22.04)"
echo "========================================="

# ---- 1. 安装 ROS2 Humble (如未安装) ----
if ! command -v ros2 &>/dev/null; then
    echo "[1/5] 安装 ROS2 Humble..."
    sudo apt update && sudo apt install -y curl gnupg lsb-release
    sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
        -o /usr/share/keyrings/ros-archive-keyring.gpg
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] \
        http://packages.ros.org/ros2/ubuntu $(lsb_release -cs) main" \
        | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
    sudo apt update
    sudo apt install -y ros-humble-ros-base python3-colcon-common-extensions
    echo "source /opt/ros/humble/setup.bash" >> ~/.bashrc
    source /opt/ros/humble/setup.bash
else
    echo "[1/5] ROS2 已安装 ✓"
    source /opt/ros/humble/setup.bash
fi

# ---- 2. 安装 micro_ros_agent ----
echo "[2/5] 安装 micro_ros_agent..."

if ! ros2 pkg list | grep -q micro_ros_agent; then
    mkdir -p ~/micro_ros_ws/src
    cd ~/micro_ros_ws
    if [ ! -d src/micro_ros_setup ]; then
        git clone -b humble https://github.com/micro-ROS/micro_ros_setup.git src/micro_ros_setup
    fi
    rosdep update
    rosdep install --from-paths src --ignore-src -y
    colcon build
    source install/local_setup.bash
    ros2 run micro_ros_setup create_agent_ws.sh
    ros2 run micro_ros_setup build_agent.sh
    source install/local_setup.bash
    echo "source ~/micro_ros_ws/install/local_setup.bash" >> ~/.bashrc
else
    echo "[2/5] micro_ros_agent 已安装 ✓"
fi

# ---- 3. 安装 usbipd-win 到 Windows (手动步骤提示) ----
echo "[3/5] USB 设备转发到 WSL"
echo ""
echo "  请在 Windows PowerShell (管理员) 中执行以下命令:"
echo ""
echo "    winget install usbipd"
echo "    usbipd list"
echo "    usbipd bind --busid <ESP32-P4-USB-BUSID> --force"
echo "    usbipd attach --wsl --busid <ESP32-P4-USB-BUSID>"
echo ""
echo "  然后在 WSL 中检查设备:"
echo "    ls /dev/ttyUSB*  或  ls /dev/ttyACM*"
echo ""

# ---- 4. 构建自定义消息和服务 ----
echo "[4/5] 构建 servo_msgs..."
cd "$(dirname "$0")"
rosdep install --from-paths src --ignore-src -y
colcon build --symlink-install
source install/local_setup.bash
echo "source $(pwd)/install/local_setup.bash" >> ~/.bashrc
echo "[4/5] servo_msgs 构建完成 ✓"

# ---- 5. 验证 ----
echo "[5/5] 验证..."
source install/local_setup.bash
ros2 interface list | grep servo_msgs && echo "  servo_msgs interfaces OK ✓" || echo "  请检查!"

echo ""
echo "========================================="
echo " 配置完成!"
echo ""
echo " 使用步骤:"
echo "   1. 确保 ESP32 已烧录固件并连接 USB"
echo "   2. 在 WSL 终端1: ros2 run micro_ros_agent micro_ros_agent serial --dev /dev/ttyUSB0 -b 115200"
echo "   3. 在 WSL 终端2: ros2 run servo_controller servo_controller"
echo ""
echo " 快速测试 (终端2):"
echo "   ros2 topic pub /servo_command servo_msgs/msg/ServoCommand \"{id: 1, position: 2000, time_ms: 500}\""
echo "   ros2 topic echo /servo_state"
echo "   ros2 service call /servo_ping servo_msgs/srv/Ping \"{id: 1}\""
echo "   ros2 service call /servo_set_torque servo_msgs/srv/SetTorque \"{id: 1, enable: true}\""
echo "========================================="
