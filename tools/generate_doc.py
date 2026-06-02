#!/usr/bin/env python3
"""生成 ESP32 舵机控制项目完整技术文档"""

from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
import os

doc = Document()

# ========== 样式设置 ==========
style = doc.styles['Normal']
font = style.font
font.name = '等线'
font.size = Pt(11)

for level in range(1, 4):
    heading_style = doc.styles[f'Heading {level}']
    heading_style.font.color.rgb = RGBColor(0x1A, 0x3C, 0x6E)

# ========== 封面 ==========
doc.add_paragraph()
doc.add_paragraph()
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = title.add_run('ESP32-P4 多舵机控制系统\n技术文档')
run.font.size = Pt(28)
run.font.bold = True
run.font.color.rgb = RGBColor(0x1A, 0x3C, 0x6E)

subtitle = doc.add_paragraph()
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = subtitle.add_run('DS-S009 伺服舵机 × ESP32-P4 × micro-ROS × ROS2')
run.font.size = Pt(14)
run.font.color.rgb = RGBColor(0x666666)

info = doc.add_paragraph()
info.alignment = WD_ALIGN_PARAGRAPH.CENTER
info.add_run('\n芯片: ESP32-P4\n固件框架: ESP-IDF 5.4.4\n中间件: micro-ROS (Micro XRCE-DDS)\n上位机: ROS2 Humble\n舵机协议: DS-S009 / LX-16A 兼容').font.size = Pt(11)

doc.add_page_break()

# ========== TOC ==========
doc.add_heading('目录', level=1)
toc_items = [
    '1. 项目概述',
    '2. 硬件架构',
    '3. 软件架构与数据流',
    '4. 文件结构与功能说明',
    '5. 核心代码详解',
    '  5.1 main.cpp — 主控逻辑',
    '  5.2 micro_ros_task.cpp — ROS2 通信',
    '  5.3 servo_state_db — 状态数据库',
    '  5.4 usjt_transport — USB 传输层',
    '  5.5 DSServo — 舵机驱动库',
    '6. 配置指南',
    '7. 编译与烧录',
    '8. 测试操作流程',
    '9. 通信协议 (ROS2 Topic)',
    '10. 异常处理机制',
    '11. 常见问题与调试',
    '12. 如何修改代码',
    '附录 A: 舵机寄存器表',
    '附录 B: ROS2 命令速查',
    '附录 C: 引脚定义',
]
for item in toc_items:
    p = doc.add_paragraph(item)
    p.paragraph_format.space_after = Pt(2)

doc.add_page_break()

# ========== 1. 项目概述 ==========
doc.add_heading('1. 项目概述', level=1)
doc.add_paragraph(
    '本项目实现了一套完整的伺服舵机远程控制系统：ESP32-P4 通过 UART 半双工总线 '
    '控制 4 个 DS-S009 智能舵机，同时通过 USB Serial/JTAG 链路将舵机状态实时发布到 '
    'ROS2 网络，并接收来自 ROS2 上位机的控制指令。'
)
doc.add_heading('核心能力', level=2)
bullets = [
    '实时控制：支持单舵机/多舵机/同步写三种位置控制模式',
    '状态反馈：10Hz 频率上报所有舵机的位置、速度、电压、温度、异常状态',
    '手动/自动双模式：默认纯手动控制，可选自动运动序列',
    '智能初始化：自动检测舵机波特率，支持批量波特率升级 (115200→1Mbps)',
    '异常保护：单舵机异常只停该舵机，其他继续工作',
    'ROS2 集成：通过 micro-ROS Agent 桥接到标准 ROS2 网络',
]
for b in bullets:
    doc.add_paragraph(b, style='List Bullet')

doc.add_heading('技术栈', level=2)
rows = [
    ('层级', '技术', '说明'),
    ('MCU', 'ESP32-P4 (RISC-V 双核)', 'ESP-IDF 5.4.4 + FreeRTOS SMP'),
    ('舵机通信', 'UART1, 1Mbps, 半双工', 'DS-S009 私有协议，大端字节序'),
    ('ROS2 链路', 'micro-ROS + USB Serial/JTAG', 'Micro XRCE-DDS 协议'),
    ('上位机', 'ROS2 Humble (Ubuntu 22.04 WSL)', 'Python 节点 + micro_ros_agent'),
    ('传输层', '自定义 USB-Serial-JTAG 传输', 'usjt_transport.c'),
]
table = doc.add_table(rows=len(rows), cols=3, style='Light Grid Accent 1')
for i, row in enumerate(rows):
    for j, cell_text in enumerate(row):
        table.cell(i, j).text = cell_text
        if i == 0:
            table.cell(i, j).paragraphs[0].runs[0].bold = True

doc.add_page_break()

# ========== 2. 硬件架构 ==========
doc.add_heading('2. 硬件架构', level=1)

doc.add_heading('2.1 连接拓扑', level=2)
doc.add_paragraph(
    'ESP32-P4 开发板通过两组 USB 和一组 UART 与外部通信：'
)

doc.add_paragraph(
    '┌─────────────────────────────────────────────────────┐\n'
    '│                    你的 PC (Windows 11)              │\n'
    '│  ┌──────────┐  ┌───────────┐  ┌──────────────────┐  │\n'
    '│  │  cmd     │  │PowerShell │  │  WSL Ubuntu 22.04│  │\n'
    '│  │  烧录    │  │ usbipd    │  │  micro_ros_agent │  │\n'
    '│  │  COM6 ───┼──┼── CH343 ──┼──┤  ROS2 Humble     │  │\n'
    '│  │  monitor │  │           │  │  servo_controller│  │\n'
    '│  └──────────┘  │  COM5 ────┼──┤  /dev/ttyACM0   │  │\n'
    '│                │  USB JTAG │  │                  │  │\n'
    '│                └───────────┘  └──────────────────┘  │\n'
    '└────────────────────┬────────────────────────────────┘\n'
    '                     │ USB\n'
    '    ┌────────────────┴──────────────────┐\n'
    '    │        ESP32-P4 开发板             │\n'
    '    │  ┌──────────┐  ┌───────────────┐   │\n'
    '    │  │  CH343   │  │ ESP32-P4 芯片 │   │\n'
    '    │  │ UART→USB │  │               │   │\n'
    '    │  │ (COM6)   │  │ USB Serial    │   │\n'
    '    │  │          │  │ JTAG (COM5)   │   │\n'
    '    │  └────┬─────┘  └──────┬────────┘   │\n'
    '    │       │ UART0          │ UART1      │\n'
    '    │       │ GPIO 37,38     │ GPIO 32,36 │\n'
    '    │       │ (printf 控制台) │ (舵机总线)  │\n'
    '    │       │               │ 1Mbps       │\n'
    '    └───────┼───────────────┼─────────────┘\n'
    '            │               │\n'
    '            │    ┌──────────┴──────────────┐\n'
    '            │    │   DS-S009 舵机 ×4       │\n'
    '            │    │   ID=1,2,3,4           │\n'
    '            │    │   位置: 0~4095 (0°~270°)│\n'
    '            │    │   供电: 6-8.4V          │\n'
    '            │    └─────────────────────────┘\n'
)

doc.add_heading('2.2 引脚定义', level=2)
rows = [
    ('信号', 'ESP32 引脚', '连接目标', '说明'),
    ('UART0 TX', 'GPIO 37', 'CH343 RX', 'printf 控制台输出 (COM6)'),
    ('UART0 RX', 'GPIO 38', 'CH343 TX', '烧录数据接收 (COM6)'),
    ('UART1 TX', 'GPIO 36', '舵机总线 DATA', '舵机控制指令发送'),
    ('UART1 RX', 'GPIO 32', '舵机总线 DATA', '舵机应答数据接收'),
    ('USB D+/D-', 'IO20/IO19', 'PC USB (COM5)', 'micro-ROS 数据传输'),
]
table = doc.add_table(rows=len(rows), cols=4, style='Light Grid Accent 1')
for i, row in enumerate(rows):
    for j, cell_text in enumerate(row):
        table.cell(i, j).text = cell_text
        if i == 0:
            table.cell(i, j).paragraphs[0].runs[0].bold = True

doc.add_heading('2.3 硬件注意事项', level=2)
notes = [
    '舵机需要独立电源（6-8.4V），不可从 ESP32 的 3.3V/5V 取电',
    '舵机数据线为半双工，需要电平匹配（舵机 5V TTL，ESP32 3.3V），建议加电平转换',
    'DS_BROADCAST_ID = 254：广播 ID，可同时控制所有舵机',
    '位置值 0~4095 对应舵机 0°~270°，中位 = 2048',
]
for n in notes:
    doc.add_paragraph(n, style='List Bullet')

doc.add_page_break()

# ========== 3. 软件架构 ==========
doc.add_heading('3. 软件架构与数据流', level=1)

doc.add_heading('3.1 三层架构', level=2)
doc.add_paragraph(
    '系统采用三层分布式架构：'
)
doc.add_paragraph(
    'ESP32 固件层 (FreeRTOS)          PC 桥接层 (WSL)            上位机层 (WSL)\n'
    '┌─────────────────────┐    ┌──────────────────┐    ┌───────────────────┐\n'
    '│ perception_task 10Hz│    │                  │    │ servo_controller  │\n'
    '│  → 读取舵机状态      │    │ micro_ros_agent  │    │  → 订阅 servo_state│\n'
    '│  → 异常检测 & 关扭矩  │    │                  │    │  → 发布 servo_cmd  │\n'
    '│  → 写入 StateDB      │    │ serial --dev     │    │                   │\n'
    '│                      │    │ /dev/ttyACM0     │    │                   │\n'
    '│ control_task 30Hz    │    │                  │    │                   │\n'
    '│  → 处理 ROS2 指令队列 │───→│ XRCE-DDS ←────→│←───│                   │\n'
    '│  → 自动/手动 运动序列 │    │ over USB Serial  │    │                   │\n'
    '│                      │    │ JTAG (COM5)      │    │                   │\n'
    '│ micro_ros_task       │    │                  │    │                   │\n'
    '│  → 发布 /servo_state │    │                  │    │                   │\n'
    '│  → 订阅 /servo_cmd   │    │                  │    │                   │\n'
    '└─────────────────────┘    └──────────────────┘    └───────────────────┘\n'
)

doc.add_heading('3.2 FreeRTOS 任务架构', level=2)
rows = [
    ('任务名', '频率', '优先级', '栈大小', '职责'),
    ('perception', '10Hz', 6 (最高)', '4096', '轮询读取舵机反馈，异常检测，写入 StateDB'),
    ('control', '30Hz', 5', '4096', '处理 ROS2 指令队列，执行运动序列/手动控制'),
    ('microros', '事件驱动', '4 (最低)', '8192', 'micro-ROS 初始化，发布状态/订阅指令'),
]
table = doc.add_table(rows=len(rows), cols=5, style='Light Grid Accent 1')
for i, row in enumerate(rows):
    for j, cell_text in enumerate(row):
        table.cell(i, j).text = cell_text
        if i == 0:
            table.cell(i, j).paragraphs[0].runs[0].bold = True

doc.add_heading('3.3 数据流', level=2)
doc.add_paragraph(
    '上行 (ESP32 → PC):\n'
    '  perception_task 读舵机 → StateDB.updateServo()\n'
    '  → micro_ros_task timer 回调 getAllServos() → rcl_publish()\n'
    '  → /servo_state (10Hz)\n\n'
    '下行 (PC → ESP32):\n'
    '  ROS2 topic /servo_command → micro_ros_task cmd_callback()\n'
    '  → 解析 ID 253/254/其他 → ServoStateDB.sendCommand()\n'
    '  → control_task receiveCommand() → servo.setPosition/setTorque\n'
)

doc.add_page_break()

# ========== 4. 文件结构 ==========
doc.add_heading('4. 文件结构与功能说明', level=1)

doc.add_heading('4.1 ESP32 固件 (需要关注的文件)', level=2)
rows = [
    ('文件', '功能', '修改频率'),
    ('main/main.cpp', '主入口 + control_task + perception_task', '★★★ 高'),
    ('main/micro_ros_task.cpp', 'micro-ROS 节点初始化和数据收发', '★★ 中'),
    ('main/servo_state_db.h/cpp', '舵机状态数据库 + 指令队列', '★ 低'),
    ('main/usjt_transport.c/h', 'USB Serial/JTAG 传输层', '★ 低'),
    ('components/ds_servo/DSServo.cpp/h', 'DS-S009 舵机协议驱动', '☆ 极低'),
    ('CMakeLists.txt', '项目构建配置', '☆ 极低'),
    ('main/CMakeLists.txt', '组件注册', '☆ 极低'),
    ('sdkconfig', 'ESP-IDF 项目配置', '★ 低'),
    ('build_esp.bat', 'Windows 编译脚本', '☆ 极低'),
]
table = doc.add_table(rows=len(rows), cols=3, style='Light Grid Accent 1')
for i, row in enumerate(rows):
    for j, cell_text in enumerate(row):
        table.cell(i, j).text = cell_text
        if i == 0:
            table.cell(i, j).paragraphs[0].runs[0].bold = True

doc.add_heading('4.2 ROS2 工作空间', level=2)
rows = [
    ('文件', '功能'),
    ('ros2_ws/src/servo_msgs/', '自定义 ROS2 消息和服务定义'),
    ('ros2_ws/src/servo_controller/servo_controller/servo_controller.py', 'Python ROS2 控制节点'),
    ('ros2_ws/src/servo_controller/setup.py', 'Python 包安装配置'),
    ('~/microros_ws/src/micro_ros_agent/', 'micro-ROS Agent (PC 桥接)'),
]
table = doc.add_table(rows=len(rows), cols=2, style='Light Grid Accent 1')
for i, row in enumerate(rows):
    for j, cell_text in enumerate(row):
        table.cell(i, j).text = cell_text
        if i == 0:
            table.cell(i, j).paragraphs[0].runs[0].bold = True

doc.add_page_break()

# ========== 5. 核心代码详解 ==========
doc.add_heading('5. 核心代码详解', level=1)

# ---------- 5.1 main.cpp ----------
doc.add_heading('5.1 main.cpp — 主控逻辑', level=2)

doc.add_heading('5.1.1 配置区 (行 10-36)', level=3)
doc.add_paragraph(
    '所有可调参数集中在文件开头，修改后重编译即可：\n\n'
    '  SERVO_UART_NUM = UART_NUM_1    // 舵机使用 UART1\n'
    '  SERVO_TX_PIN = 36, SERVO_RX_PIN = 32  // 舵机通信引脚\n'
    '  SERVO_BAUD_RATE = 1000000      // 目标工作波特率 1M\n'
    '  SERVO_FACTORY_BAUD = 115200    // 出厂默认波特率\n'
    '  CONTROL_FREQ_HZ = 30           // 控制循环频率\n'
    '  PERCEPTION_FREQ_HZ = 10        // 感知/上报频率\n'
    '  SERVO_IDS[] = {1, 2, 3, 4}    // 舵机 ID 列表\n'
)

doc.add_heading('5.1.2 smart_baud_init() — 智能波特率初始化', level=3)
doc.add_paragraph(
    '这是系统启动的第一个关键函数。流程如下：\n'
    '  1. 以目标波特率 (1M) 扫描所有舵机 ID\n'
    '  2. 全在线 → 直接运行 (快速路径)\n'
    '  3. 部分离线 → 以出厂波特率 (115200) 扫描\n'
    '  4. 找到出厂波特率的舵机 → 发送波特率升级指令\n'
    '  5. 提示用户断电重启舵机\n'
    '  6. 重启后验证所有舵机在线'
)

doc.add_heading('5.1.3 control_task() — 控制任务 (30Hz)', level=3)
doc.add_paragraph(
    '核心控制循环，每 33ms 运行一次：\n\n'
    '  while(1) {\n'
    '    1. 检查 emergency_stop 标志\n'
    '    2. 非阻塞处理 ROS2 指令队列 (receiveCommand timeout=0)\n'
    '       - SET_POSITION   → servo.setPosition()\n'
    '       - SET_TORQUE     → servo.setTorque()\n'
    '       - MODE_MANUAL    → db->setManualMode(true)\n'
    '       - MODE_AUTO      → db->setManualMode(false)\n'
    '       - EMERGENCY_STOP → 全停扭矩\n'
    '    3. 手动模式?: 跳过运动序列\n'
    '    4. 自动模式?: 按 MOTION_SERVO_N[] 时序表执行\n'
    '    5. vTaskDelayUntil 等待下一个周期\n'
    '  }\n\n'
    '关键机制：\n'
    '  - 使用二进制信号量 (uart_mutex) 保护舵机总线访问\n'
    '  - 手动/自动模式通过 ServoStateDB::_manual_mode 控制\n'
    '  - ROS2 指令优先级高于自动运动序列'
)

doc.add_heading('5.1.4 运动序列', level=3)
doc.add_paragraph(
    '每个舵机有独立的运动步进表 (MotionStep 数组)：\n\n'
    '  constexpr MotionStep MOTION_SERVO_1[] = {\n'
    '      {2000, 500}, {1000, 500}, {3000, 800}, {1000, 300}\n'
    '  };\n\n'
    '每项 {position, time_ms} 定义一个关键帧。'
    '系统按顺序循环播放，step_index 跟踪当前位置，next_tick 控制时序。'
)

doc.add_heading('5.1.5 perception_task() — 感知任务 (10Hz)', level=3)
doc.add_paragraph(
    '每秒 10 次轮询所有舵机状态：\n\n'
    '  对每个舵机 ID:\n'
    '    1. getPosition(id)       // 当前位置\n'
    '    2. getServoStatus(id)    // 异常状态码\n'
    '    3. (可选) getSpeed/getVoltage/getTemperature\n'
    '    4. 若 status != 0 → 打印异常详情 + 关闭该舵机扭矩\n'
    '    5. 写入 StateDB 供 micro-ROS 发布\n\n'
    '异常状态码解析：\n'
    '  bit4 (0x10): 堵转保护\n'
    '  bit3 (0x08): 过流保护\n'
    '  bit2 (0x04): 过温保护\n'
    '  bit1 (0x02): 过压保护\n'
    '  bit0 (0x01): 欠压保护'
)

doc.add_heading('5.1.6 app_main() — 主入口', level=3)
doc.add_paragraph(
    '  1. 创建 uart_mutex (二进制信号量)\n'
    '  2. 调用 smart_baud_init() 初始化舵机\n'
    '  3. 创建 3 个 FreeRTOS 任务\n'
    '     - perception (优先级 6)\n'
    '     - control (优先级 5)\n'
    '     - microros (优先级 4)\n'
    '  4. FreeRTOS 调度器接管'
)

doc.add_page_break()

# ---------- 5.2 micro_ros_task.cpp ----------
doc.add_heading('5.2 micro_ros_task.cpp — ROS2 通信', level=2)

doc.add_heading('5.2.1 初始化流程', level=3)
doc.add_paragraph(
    '  1. 注册自定义 USB Serial/JTAG 传输层\n'
    '     rmw_uros_set_custom_transport(true, NULL, open, close, write, read)\n'
    '  2. 循环等待 micro_ros_agent (每 2 秒重试)\n'
    '     while(rclc_support_init != OK) { retry++; delay(2000); }\n'
    '  3. 创建节点 "esp32_servo_controller"\n'
    '  4. 创建 Publisher: /servo_state (std_msgs/Int32MultiArray)\n'
    '  5. 创建 Subscriber: /servo_command (std_msgs/Int32MultiArray)\n'
    '  6. 创建 Timer: 100ms → 每 100ms 发布一次舵机状态\n'
    '  7. 进入 spin 循环\n'
)

doc.add_heading('5.2.2 协议编码 (cmd_callback)', level=3)
doc.add_paragraph(
    '下行指令使用 Int32MultiArray 编码 triplets：\n\n'
    '  [ID, ARG1, ARG2, ID, ARG1, ARG2, ...]\n\n'
    'ID = 253 → 扭矩控制\n'
    '  [253, servo_id, 0/1]\n'
    '  servo_id=255 表示全部 (广播)\n\n'
    'ID = 254 → 模式切换\n'
    '  [254, 1, 0] → 手动模式 (停止自动运动序列)\n'
    '  [254, 0, 0] → 自动模式 (恢复运动序列)\n\n'
    '其他 ID → 位置控制\n'
    '  [id, position, time_ms]\n'
    '  一条消息可含多个 triplets，同时控制多个舵机'
)

doc.add_heading('5.2.3 状态上报 (timer_callback)', level=3)
doc.add_paragraph(
    '  每 100ms 从 StateDB 读取所有在线舵机快照\n'
    '  编码为 [id1, pos1, status1, id2, pos2, status2, ...]\n'
    '  发布到 /servo_state topic'
)

doc.add_page_break()

# ---------- 5.3 servo_state_db ----------
doc.add_heading('5.3 servo_state_db — 状态数据库', level=2)
doc.add_paragraph(
    'ServoStateDB 是固件的"数据中心"，线程安全的共享状态存储：\n\n'
    '  核心数据结构:\n'
    '    ServoSnapshot _servos[MAX_SERVO_COUNT]  // 舵机状态快照数组\n'
    '    QueueHandle_t _cmd_queue               // FreeRTOS 指令队列 (32 深度)\n'
    '    SemaphoreHandle_t _mutex               // 状态读写互斥锁\n'
    '    volatile bool _manual_mode             // 手动/自动模式标志\n'
    '    volatile bool _emergency_stop          // 紧急停止标志\n\n'
    '  公开方法:\n'
    '    updateServo()/getServo()/getAllServos() → 状态读写\n'
    '    sendCommand()/receiveCommand()          → 指令队列操作\n'
    '    isManualMode()/setManualMode()          → 模式控制\n'
)

doc.add_page_break()

# ---------- 5.4 usjt_transport ----------
doc.add_heading('5.4 usjt_transport — USB 传输层', level=2)
doc.add_paragraph(
    'usjt_transport.c 实现了 micro-ROS 的自定义传输层接口 (uxrCustomTransport)。\n\n'
    '使用 ESP32-P4 内置的 USB Serial/JTAG 外设：\n'
    '  - usb_serial_jtag_driver_install()   → 安装 USB Serial/JTAG 驱动\n'
    '  - usb_serial_jtag_write_bytes()      → 发送 XRCE-DDS 帧\n'
    '  - usb_serial_jtag_read_bytes()       → 接收 XRCE-DDS 帧\n\n'
    '配置 (sdkconfig):\n'
    '  CONFIG_MICROROS_USJT_TX_BUF_SIZE = 512\n'
    '  CONFIG_MICROROS_USJT_RX_BUF_SIZE = 512\n\n'
    '特点:\n'
    '  - 无需外部 USB-UART 芯片，使用 ESP32-P4 内置 USB 控制器\n'
    '  - 波特率: 115200 (与 agent 一致)\n'
    '  - framing=true: micro-ROS 自行处理帧同步'
)

doc.add_page_break()

# ---------- 5.5 DSServo ----------
doc.add_heading('5.5 DSServo — 舵机驱动库', level=2)
doc.add_paragraph(
    'DSServo 类封装了 DS-S009 舵机的完整通信协议。\n\n'
    '协议包格式:\n'
    '  发送: [0xFF][0xFF][ID][LEN][CMD][PARAMS...][CHECKSUM]\n'
    '  应答: [0xFF][0xF5][ID][LEN][STATUS][PARAMS...][CHECKSUM]\n\n'
    '核心方法分类:\n\n'
    '系统控制:\n'
    '  ping(id)              - 查询舵机是否在线 (超时 20ms)\n'
    '  setServoBaudRate(id,val) - 修改舵机波特率 (需解锁 EEPROM)\n'
    '  changeHostBaudRate(baud) - 修改主机波特率\n\n'
    '运动控制:\n'
    '  setTorque(id, enable)  - 开关扭矩 (id=254=广播)\n'
    '  setPosition(id,pos,ms) - 设置目标位置和时间\n'
    '  syncWritePosition(...) - 同步写 (多舵机同时开始运动)\n\n'
    '状态读取:\n'
    '  getPosition(id) - 返回 0~4095，失败返回 -1\n'
    '  getSpeed(id)    - 当前速度 (单位: 0.111 rpm)\n'
    '  getVoltage(id)  - 当前电压 (单位: 0.1V)\n'
    '  getTemperature(id) - 当前温度 (°C)\n'
    '  getServoStatus(id) - 最后一次应答的异常状态码\n\n'
    '数据格式: 所有多字节值使用大端 (MSB first)'
)

doc.add_page_break()

# ========== 6. 配置指南 ==========
doc.add_heading('6. 配置指南', level=1)

doc.add_heading('6.1 ESP32 固件配置', level=2)
doc.add_paragraph('修改 main.cpp 开头的配置区：')
rows = [
    ('参数', '默认值', '说明'),
    ('SERVO_BAUD_RATE', '1000000', '目标舵机波特率 (1M)'),
    ('SERVO_FACTORY_BAUD', '115200', '出厂默认波特率'),
    ('SERVO_TX_PIN / SERVO_RX_PIN', '36 / 32', '舵机通信 UART 引脚'),
    ('SERVO_IDS[]', '{1,2,3,4}', '舵机 ID 列表'),
    ('CONTROL_FREQ_HZ', '30', '控制循环频率'),
    ('PERCEPTION_FREQ_HZ', '10', '感知/上报频率'),
    ('READ_SPEED / READ_VOLTAGE / READ_TEMP', 'false', '是否读取速度/电压/温度 (提高性能可关闭)'),
]
table = doc.add_table(rows=len(rows), cols=3, style='Light Grid Accent 1')
for i, row in enumerate(rows):
    for j, cell_text in enumerate(row):
        table.cell(i, j).text = cell_text
        if i == 0:
            table.cell(i, j).paragraphs[0].runs[0].bold = True

doc.add_heading('6.2 sdkconfig 关键项', level=2)
doc.add_paragraph(
    '运行 idf.py menuconfig 可图形化修改。关键配置项：\n\n'
    '  CONFIG_ESP_CONSOLE_UART=y → 控制台走 UART0 (COM6)\n'
    '  CONFIG_ESP_CONSOLE_UART_NUM=0\n'
    '  CONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG=y → USB JTAG 作辅助\n'
    '  CONFIG_MICROROS_USJT_TX_BUF_SIZE=512  → micro-ROS 发送缓冲\n'
    '  CONFIG_MICROROS_USJT_RX_BUF_SIZE=512  → micro-ROS 接收缓冲\n'
    '  CONFIG_MICROROS_TASK_STACK_SIZE=8192  → micro-ROS 任务栈\n'
    '  CONFIG_MICROROS_TASK_PRIO=4           → micro-ROS 任务优先级\n'
    '  CONFIG_ESPTOOLPY_FLASHSIZE="2MB"      → Flash 大小\n'
    '  CONFIG_ESPTOOLPY_FLASHMODE="dio"      → Flash 模式\n'
)

doc.add_heading('6.3 运动序列配置', level=2)
doc.add_paragraph(
    '修改 main.cpp 中的 MOTION_SERVO_N[] 数组：\n\n'
    '  constexpr MotionStep MOTION_SERVO_1[] = {\n'
    '      {position, time_ms},   // 第 1 步: 目标位置, 运动时间\n'
    '      {position, time_ms},   // 第 2 步\n'
    '      ...\n'
    '  };\n\n'
    '位置范围: 0~4095 (对应 0°~270°)\n'
    '时间范围: 实际运动时间 (ms)，舵机会自动调速\n'
    '步数不限，系统循环播放\n\n'
    '如果某个 ID 没有对应的表，会使用 MOTION_DEFAULT'
)

doc.add_page_break()

# ========== 7. 编译与烧录 ==========
doc.add_heading('7. 编译与烧录', level=1)

doc.add_heading('方法一: VS Code (推荐)', level=2)
doc.add_paragraph(
    '  1. 安装 Espressif IDF 扩展\n'
    '  2. Ctrl+Shift+P → ESP-IDF: Configure ESP-IDF extension\n'
    '  3. 选择 "Use Existing Setup" → 填入路径:\n'
    '     ESP-IDF Path: D:\\eeeessspppp\\v5.4.4\\esp-idf\n'
    '     Tools Path: D:\\222222\n'
    '  4. 点击底部状态栏 🔨 (Build)\n'
    '  5. 点击底部状态栏 ⚡ (Flash) → 选择 COM6'
)

doc.add_heading('方法二: 命令行', level=2)
doc.add_paragraph(
    '  打开 cmd，依次执行:\n\n'
    '  cd /d D:\\servo_1\\dsservo2\n'
    '  set IDF_PATH=D:\\eeeessspppp\\v5.4.4\\esp-idf\n'
    '  set IDF_TOOLS_PATH=d:\\222222\n'
    '  call D:\\eeeessspppp\\v5.4.4\\esp-idf\\export.bat\n'
    '  d:\\222222\\python_env\\idf5.4_py3.11_env\\Scripts\\python.exe ^\n'
    '      D:\\eeeessspppp\\v5.4.4\\esp-idf\\tools\\idf.py build\n'
    '  d:\\222222\\python_env\\idf5.4_py3.11_env\\Scripts\\python.exe ^\n'
    '      D:\\eeeessspppp\\v5.4.4\\esp-idf\\tools\\idf.py -p COM6 flash'
)

doc.add_page_break()

# ========== 8. 测试操作流程 ==========
doc.add_heading('8. 测试操作流程', level=1)

doc.add_heading('8.1 四个终端', level=2)
rows = [
    ('终端', '程序', '命令/操作', '可否关闭'),
    ('cmd 或 VS Code', '编译烧录', 'idf.py -p COM6 flash', '烧完可关'),
    ('PowerShell (管理员)', 'usbipd', 'usbipd attach --wsl --busid 2-2', '做完可关'),
    ('WSL #1', 'micro_ros_agent', '~/microros_ws/.../micro_ros_agent serial --dev /dev/ttyACM0 -b 115200', '不能关'),
    ('WSL #2', 'ROS2 控制', 'ros2 topic pub ...', '随时用'),
]
table = doc.add_table(rows=len(rows), cols=4, style='Light Grid Accent 1')
for i, row in enumerate(rows):
    for j, cell_text in enumerate(row):
        table.cell(i, j).text = cell_text
        if i == 0:
            table.cell(i, j).paragraphs[0].runs[0].bold = True

doc.add_heading('8.2 启动顺序 (严格执行)', level=2)
doc.add_paragraph(
    '  1. cmd: 编译 + 烧录 ESP32\n'
    '  2. PowerShell: usbipd attach --wsl --busid 2-2\n'
    '  3. WSL #1: 启动 micro_ros_agent (看到 "running... fd: 3")\n'
    '  4. WSL #2: 发 ROS2 指令控制舵机\n\n'
    '注意: agent 必须在 ESP32 初始化 micro-ROS 之前运行。'
    '固件已内置重试循环 (每 2 秒)，但先开 agent 更快。'
)

doc.add_heading('8.3 每次重新烧录后', level=2)
doc.add_paragraph(
    'ESP32 烧录时复位 → COM5 短暂断开 → usbipd 失效\n'
    '→ 需要在 PowerShell 重新执行: usbipd attach --wsl --busid 2-2\n'
    '→ agent 会自动重连'
)

doc.add_page_break()

# ========== 9. 通信协议 ==========
doc.add_heading('9. 通信协议 (ROS2 Topic)', level=1)

doc.add_heading('9.1 状态上报 /servo_state', level=2)
doc.add_paragraph(
    '  类型: std_msgs/msg/Int32MultiArray\n'
    '  频率: 10Hz\n'
    '  格式: [id1, pos1, status1, id2, pos2, status2, ...]\n'
    '  示例: [1, 1500, 0, 2, 2048, 0, 3, 1000, 0, 4, 3000, 0]\n'
    '        ↑ 4 个舵机，各 3 个 int32\n'
    '  status=0 表示正常'
)

doc.add_heading('9.2 控制指令 /servo_command', level=2)
doc.add_paragraph(
    '  类型: std_msgs/msg/Int32MultiArray\n'
    '  格式: [ID, ARG1, ARG2, ...] triplets\n'
)

rows = [
    ('指令', '格式', '示例', '说明'),
    ('位置控制', '[id, pos, time_ms]', '[1, 1500, 500]', 'id=1 舵机，位置 1500，500ms 内完成'),
    ('多舵机', '[1,1000,300,2,2000,500,...]', '一条消息控制多个', 'triplets 拼接'),
    ('扭矩关', '[253, id, 0]', '[253, 255, 0]', 'id=255=全部关扭矩'),
    ('扭矩开', '[253, id, 1]', '[253, 1, 1]', 'id=1 开扭矩'),
    ('手动模式', '[254, 1, 0]', '', '停止自动运动序列'),
    ('自动模式', '[254, 0, 0]', '', '恢复自动运动序列'),
]
table = doc.add_table(rows=len(rows), cols=4, style='Light Grid Accent 1')
for i, row in enumerate(rows):
    for j, cell_text in enumerate(row):
        table.cell(i, j).text = cell_text
        if i == 0:
            table.cell(i, j).paragraphs[0].runs[0].bold = True

doc.add_page_break()

# ========== 10. 异常处理 ==========
doc.add_heading('10. 异常处理机制', level=1)

doc.add_paragraph(
    '系统有两级异常保护：\n\n'
    '第一级：舵机硬件保护 (DS-S009 内置)\n'
    '  舵机自身检测过温/过流/堵转/过压/欠压，通过状态码反馈\n\n'
    '第二级：固件异常处理 (perception_task)\n'
    '  每秒 10 次轮询舵机状态码\n'
    '  当 status != 0 时:\n'
    '    1. 打印详细异常信息 (原因 + 舵机ID)\n'
    '    2. 仅关闭异常舵机的扭矩 (不波及其他舵机)\n'
    '    3. 继续监控其他舵机\n\n'
    '异常状态码:\n'
    '  0x10 (bit4): 堵转保护 → 舵机遇到阻力\n'
    '  0x08 (bit3): 过流保护 → 电流过大\n'
    '  0x04 (bit2): 过温保护 → 温度过高，需冷却\n'
    '  0x02 (bit1): 过压保护 → 供电电压偏高\n'
    '  0x01 (bit0): 欠压保护 → 供电电压偏低'
)

doc.add_page_break()

# ========== 11. 常见问题与调试 ==========
doc.add_heading('11. 常见问题与调试', level=1)

problems = [
    ('舵机完全不响应',
     '1. 检查舵机供电 (6-8.4V)\n'
     '2. 检查 UART1 接线 (TX→GPIO36, RX→GPIO32)\n'
     '3. 查看 monitor 的 [INIT] 日志\n'
     '4. 是否波特率不匹配？先用 115200 测试'),

    ('idf.py 找不到',
     '1. 必须先 call export.bat 配环境\n'
     '2. 或使用 VS Code ESP-IDF 插件\n'
     '3. 确认 IDF_PATH 和 IDF_TOOLS_PATH'),

    ('micro_ros_agent 连不上',
     '1. 确认 usbipd attach 成功 (ls /dev/ttyACM0)\n'
     '2. 确认 agent 在 ESP32 启动前运行\n'
     '3. 固件会每 2 秒重试，观察 monitor 的 retry 计数\n'
     '4. 检查 BUSID (可能变成 2-3 等其他值，usbipd list 确认)'),

    ('ROS2 node 不出现',
     '1. 确认 agent 日志有 participant/topic/publisher/subscriber 创建\n'
     '2. ros2 node list 查看节点\n'
     '3. 确认 source 了 ROS2 环境'),

    ('[感知] 任务无输出',
     '1. 10Hz 感知每 10 次才打印一次 (约 1 秒)\n'
     '2. 紧急停止期间感知暂停\n'
     '3. 检查舵机 ID 是否正确'),

    ('舵机过温保护',
     '1. 让舵机冷却 (拔电 2-3 分钟)\n'
     '2. 减小运动幅度或频率\n'
     '3. 关闭不必要的状态读取 (READ_SPEED=false 等)'),
]
for title, solution in problems:
    doc.add_heading(title, level=3)
    doc.add_paragraph(solution)

doc.add_page_break()

# ========== 12. 修改代码指南 ==========
doc.add_heading('12. 如何修改代码', level=1)

doc.add_heading('12.1 修改舵机数量和 ID', level=2)
doc.add_paragraph(
    '编辑 main.cpp 配置区:\n\n'
    '  constexpr uint8_t SERVO_IDS[] = {1, 2, 3, 4, 5};  // 加 ID=5\n'
    '  constexpr int SERVO_COUNT = sizeof(SERVO_IDS) / sizeof(SERVO_IDS[0]);  // 自动计算\n\n'
    '然后为新增的舵机添加运动序列:\n\n'
    '  constexpr MotionStep MOTION_SERVO_5[] = {\n'
    '      {2000, 500}, {1000, 500}\n'
    '  };\n\n'
    '并在 get_motion_table() 中添加 case 5 分支。'
)

doc.add_heading('12.2 修改运动序列', level=2)
doc.add_paragraph(
    '在 main.cpp 中编辑 MOTION_SERVO_N[] 数组:\n\n'
    '  {position, time_ms}\n'
    '  position: 0~4095 (0°=0, 270°=4095, 中位=2048)\n'
    '  time_ms: 舵机完成该动作的时间\n\n'
    '提示: 步数不限，系统自动循环。如果不需要循环，只填一组数据。'
)

doc.add_heading('12.3 修改默认模式 (启动即手动)', level=2)
doc.add_paragraph(
    '编辑 servo_state_db.cpp 构造函数:\n\n'
    '  ServoStateDB::ServoStateDB()\n'
    '      : _emergency_stop(false), _manual_mode(true)  // true=手动, false=自动\n\n'
    '当前默认: true (手动模式，不发指令舵机不动)'
)

doc.add_heading('12.4 添加新的 ROS2 指令', level=2)
doc.add_paragraph(
    '以添加"紧急停止"指令为例:\n\n'
    'Step 1 — micro_ros_task.cpp cmd_callback():\n'
    '  添加新的 ID 解析分支:\n'
    '    if (id == 252) {  // 新指令 ID\n'
    '        sc.type = ServoCmdType::EMERGENCY_STOP;\n'
    '    }\n\n'
    'Step 2 — main.cpp control_task() 命令处理:\n'
    '  case 分支已存在 EMERGENCY_STOP，无需修改\n\n'
    '如果命令类型还未定义:\n'
    '  1. servo_state_db.h: 在 ServoCmdType enum 中添加\n'
    '  2. main.cpp: 在 control_task switch 中添加 case\n'
    '  3. micro_ros_task.cpp: 在 cmd_callback 中添加 ID→type 映射\n'
    '  4. 如有需要: 在 ServoCommand struct 中添加新字段'
)

doc.add_heading('12.5 修改控制频率', level=2)
doc.add_paragraph(
    '编辑 main.cpp 配置区:\n\n'
    '  #define CONTROL_FREQ_HZ    50  // 改为 50Hz (更快)\n'
    '  #define PERCEPTION_FREQ_HZ 20  // 改为 20Hz (更快上报)\n\n'
    '注意: 频率过高会增加舵机通信负载，可能导致超时。建议 CONTROL ≤ 100Hz。'
)

doc.add_heading('12.6 修改波特率', level=2)
doc.add_paragraph(
    '编辑 main.cpp:\n\n'
    '  #define SERVO_BAUD_RATE     500000  // 改为 500K\n'
    '  #define SERVO_FACTORY_BAUD  115200  // 出厂波特率不变\n\n'
    'smart_baud_init() 会自动处理波特率升级。\n'
    '注意: 1M 是目前 DS-S009 支持的最高波特率。'
)

doc.add_heading('12.7 添加新的 FreeRTOS 任务', level=2)
doc.add_paragraph(
    '在 main.cpp 中:\n\n'
    '  1. 定义任务函数:\n'
    '    static void my_task(void *arg) { ... }\n\n'
    '  2. 在 app_main() 中创建:\n'
    '    xTaskCreate(my_task, "my_task", 4096, NULL, 3, NULL);\n'
    '               函数      名称       栈    参数  优先级 句柄\n\n'
    '优先级数字越大越优先。现有: perception=6, control=5, microros=4。\n'
    '栈大小: 简单任务 2048, 中等 4096, 使用 ROS2 最少 8192。'
)

doc.add_heading('12.8 调试技巧', level=2)
doc.add_paragraph(
    '  1. 串口调试: printf() 输出到 COM6, idf.py monitor 查看\n'
    '  2. ROS2 调试: ros2 topic echo /servo_state 实时看数据\n'
    '  3. agent 调试: agent 窗口有详细 XRCE-DDS 日志\n'
    '  4. 崩溃分析: monitor 会打印寄存器 dump 和 backtrace\n'
    '     idf.py monitor 支持 addr2line 解析崩溃地址'
)

doc.add_page_break()

# ========== 附录 ==========
doc.add_heading('附录 A: 舵机寄存器表', level=1)

rows = [
    ('地址', '名称', '长度', '读写', '说明'),
    ('0x05', 'ID', '1 byte', 'R/W', '舵机 ID (1-253), 254=广播'),
    ('0x1D', 'Torque Enable', '1 byte', 'R/W', '0=关扭矩, 1=开扭矩'),
    ('0x1E', 'Baud Rate', '1 byte', 'R/W', '1=9600, 5=115200, 9=1000000'),
    ('0x2A', 'Target Position', '2 bytes', 'R/W', '目标位置 0~4095, 大端'),
    ('0x2C', 'Run Time', '2 bytes', 'R/W', '运动时间 ms, 大端'),
    ('0x38', 'Current Position', '2 bytes', 'R', '当前位置 0~4095, 大端'),
    ('0x3A', 'Current Speed', '2 bytes', 'R', '当前速度, 大端'),
    ('0x3E', 'Current Voltage', '1 byte', 'R', '电压 ×0.1V'),
    ('0x3F', 'Current Temperature', '1 byte', 'R', '温度 °C'),
    ('0x30', 'Lock Flag', '1 byte', 'R/W', '0=解锁 EEPROM 写入, 1=锁定'),
]
table = doc.add_table(rows=len(rows), cols=5, style='Light Grid Accent 1')
for i, row in enumerate(rows):
    for j, cell_text in enumerate(row):
        table.cell(i, j).text = cell_text
        if i == 0:
            table.cell(i, j).paragraphs[0].runs[0].bold = True

doc.add_page_break()

doc.add_heading('附录 B: ROS2 命令速查', level=1)

doc.add_heading('B.1 环境准备', level=2)
doc.add_paragraph(
    '  source /opt/ros/humble/setup.bash\n'
    '  source ~/microros_ws/install/setup.bash  # (可选)'
)

doc.add_heading('B.2 状态监控', level=2)
doc.add_paragraph(
    '  ros2 node list                          # 查看在线节点\n'
    '  ros2 topic list                         # 查看所有话题\n'
    '  ros2 topic echo /servo_state            # 实时看舵机状态\n'
    '  ros2 topic hz /servo_state              # 查看发布频率\n'
    '  ros2 topic info /servo_state            # 查看话题详情'
)

doc.add_heading('B.3 舵机控制', level=2)
doc.add_paragraph(
    '  # 单舵机\n'
    '  ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray ^\n'
    '      "{data: [1, 1500, 500]}" --once\n\n'
    '  # 全部归中 (慢速)\n'
    '  ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray ^\n'
    '      "{data: [1, 2048, 1000, 2, 2048, 1000, 3, 2048, 1000, 4, 2048, 1000]}" --once\n\n'
    '  # 全部停止 (关扭矩)\n'
    '  ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray ^\n'
    '      "{data: [253, 255, 0]}" --once\n\n'
    '  # 切手动/自动\n'
    '  ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray ^\n'
    '      "{data: [254, 1, 0]}" --once   # 手动\n'
    '  ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray ^\n'
    '      "{data: [254, 0, 0]}" --once   # 自动'
)

doc.add_heading('B.4 WSL 工具', level=2)
doc.add_paragraph(
    '  ls /dev/ttyACM*          # 查看 USB 串口设备\n'
    '  usbipd list              # (PowerShell) 查看 USB 设备\n'
    '  usbipd attach --wsl --busid 2-2  # (PowerShell) 挂载 COM5'
)

doc.add_page_break()

doc.add_heading('附录 C: 完整架构总览', level=1)

doc.add_paragraph(
    '╔══════════════════════════════════════════════════════════════╗\n'
    '║                  ESP32-P4 多舵机控制系统                       ║\n'
    '╠══════════════════════════════════════════════════════════════╣\n'
    '║                                                              ║\n'
    '║  ┌───────────────────────────────────────────────────────┐  ║\n'
    '║  │  ESP32-P4 (RISC-V 双核 400MHz)                         │  ║\n'
    '║  │                                                        │  ║\n'
    '║  │  FreeRTOS SMP                                          │  ║\n'
    '║  │  ┌──────────┐ ┌──────────┐ ┌──────────────────┐       │  ║\n'
    '║  │  │perception│ │ control  │ │  micro_ros_task   │       │  ║\n'
    '║  │  │  10Hz    │ │  30Hz    │ │  事件驱动          │       │  ║\n'
    '║  │  │  优先级6 │ │  优先级5 │ │  优先级4          │       │  ║\n'
    '║  │  │  栈4KB   │ │  栈4KB   │ │  栈8KB            │       │  ║\n'
    '║  │  └────┬─────┘ └────┬─────┘ └────────┬─────────┘       │  ║\n'
    '║  │       │             │               │                   │  ║\n'
    '║  │       ▼             ▼               ▼                   │  ║\n'
    '║  │  ┌──────────────────────────────────────────────────┐  │  ║\n'
    '║  │  │              ServoStateDB                         │  │  ║\n'
    '║  │  │  (共享状态 + 指令队列 + 线程安全)                  │  │  ║\n'
    '║  │  └──────────────────────────────────────────────────┘  │  ║\n'
    '║  │       │                                                 │  ║\n'
    '║  │       ▼                                                 │  ║\n'
    '║  │  ┌──────────────────────────────────────────────┐      │  ║\n'
    '║  │  │  DSServo 驱动 (UART1, GPIO36/32, 1Mbps)      │      │  ║\n'
    '║  │  │  DS-S009 半双工协议                            │      │  ║\n'
    '║  │  └────────────────────┬─────────────────────────┘      │  ║\n'
    '║  └───────────────────────┼────────────────────────────────╝  ║\n'
    '║                          │                                   ║\n'
    '║              舵机总线 (UART 半双工)                           ║\n'
    '║         ┌──────┼──────┬──────┐                                ║\n'
    '║         ▼      ▼      ▼      ▼                                ║\n'
    '║      [舵机1] [舵机2] [舵机3] [舵机4]                           ║\n'
    '║      ID=1    ID=2    ID=3    ID=4                              ║\n'
    '║      供电: 6-8.4V                                              ║\n'
    '║                                                                ║\n'
    '╠════════════════════════════════════════════════════════════════╣\n'
    '║                                                                ║\n'
    '║  ESP32 USB Serial/JTAG ──USB──▶ WSL Ubuntu (/dev/ttyACM0)      ║\n'
    '║                                    │                           ║\n'
    '║                          micro_ros_agent (桥接)                 ║\n'
    '║                                    │                           ║\n'
    '║                          ROS2 Humble (DDS)                     ║\n'
    '║                                    │                           ║\n'
    '║              ┌─────────────────────┴──────────────┐            ║\n'
    '║              ▼                                    ▼            ║\n'
    '║     /servo_state (10Hz)               /servo_command (按需)    ║\n'
    '║     Int32MultiArray                   Int32MultiArray           ║\n'
    '║     [id,pos,status,...]              [id,pos,time,...]          ║\n'
    '║                              or [253,id,0/1]                     ║\n'
    '║                              or [254,manual/auto,0]              ║\n'
    '║                                                                ║\n'
    '╚════════════════════════════════════════════════════════════════╝\n'
)

# ========== 保存 ==========
output_path = r'D:\servo_1\ESP32舵机控制系统_技术文档.docx'
doc.save(output_path)
print(f'文档已生成: {output_path}')
