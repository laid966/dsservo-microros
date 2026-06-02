# ESP32-P4 Multi-Servo Control System / Technical Document

---

## Project Overview

This project implements a complete remote servo control system: ESP32-P4 controls 4x DS-S009 intelligent servos via UART half-duplex bus, while simultaneously publishing real-time servo states to the ROS2 network via USB Serial/JTAG and receiving control commands from a ROS2 PC node.

### Core Capabilities

- Real-time position control: single, multi, and sync-write modes
- State feedback: publishes all servo positions/speeds/voltages/temps/status at 10Hz
- Dual-mode: manual (default, silent until commanded) and auto (pre-programmed sequence)
- Smart baud-rate initialization: auto-detect, batch upgrade (115200 to 1Mbps)
- Per-servo fault isolation: only stops the failed servo, others keep working
- Full ROS2 integration via micro-ROS Agent bridge

### Tech Stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| MCU | ESP32-P4 (RISC-V dual-core 400MHz) | ESP-IDF 5.4.4 + FreeRTOS SMP |
| Servo comm | UART1, 1Mbps, half-duplex | DS-S009 proprietary protocol, big-endian |
| ROS2 link | micro-ROS + USB Serial/JTAG (COM5) | Micro XRCE-DDS protocol |
| Host | ROS2 Humble (Ubuntu 22.04 WSL2) | Python node + micro_ros_agent |
| Transport | Custom USB-Serial-JTAG transport | usjt_transport.c |

---

## Hardware Architecture

### Connection Topology

```
                   Your PC (Windows 11)
   +-----------------------------------------------+
   |  cmd          PowerShell       WSL Ubuntu      |
   |  flash COM6   usbipd           micro_ros_agent |
   |  monitor      attach COM5      ROS2 Humble     |
   +------+------------+---------------+------------+
          | USB        | USB           |
   +------+------------+---------------+------------+
   |   ESP32-P4 Development Board                  |
   |   +----------+  +--------------------------+  |
   |   |  CH343   |  |    ESP32-P4 Chip         |  |
   |   | UART0    |  |                          |  |
   |   | GPIO37,38|  | USB Serial/JTAG (COM5)  |  |
   |   | console  |  | UART1 GPIO32,36 (1Mbps)  |  |
   |   +----------+  +----------+---------------+  |
   +-----------------------------+-----------------+
                                 | UART half-duplex bus
              +------+------+----+----+
              |      |      |         |
           Servo1 Servo2 Servo3   Servo4
           ID=1   ID=2   ID=3     ID=4
           Power: 6-8.4V (external supply)
           Range: 0~4095 (0~270 deg)
```

### Pin Definitions

| Signal | ESP32 Pin | Connected To | Purpose |
|--------|-----------|-------------|---------|
| UART0 TX | GPIO 37 | CH343 RX | printf console (COM6) |
| UART0 RX | GPIO 38 | CH343 TX | Flash data receive (COM6) |
| UART1 TX | GPIO 36 | Servo bus DATA | Servo command send |
| UART1 RX | GPIO 32 | Servo bus DATA | Servo response receive |
| USB D+/D- | IO20/IO19 | PC USB (COM5) | micro-ROS data transport |

### Hardware Notes

- Servos need independent power (6-8.4V). Do NOT power from ESP32's 3.3V/5V.
- Servo data is half-duplex 5V TTL. Level shifting recommended for ESP32 (3.3V).
- DS_BROADCAST_ID = 254: broadcast ID for simultaneous control of all servos.
- Position value 0~4095 maps to 0~270 degrees. Center = 2048.

---

## Software Architecture & Data Flow

### Three-Layer Architecture

```
ESP32 Firmware (FreeRTOS)    PC Bridge (WSL)        Host (WSL)
+----------------------+  +------------------+  +-------------------+
| perception_task 10Hz |  |                  |  | servo_controller  |
|  Read servo status   |  | micro_ros_agent  |  |  Sub servo_state  |
|  Fault detect & stop |  |                  |  |  Pub servo_cmd    |
|  Write to StateDB    |  | serial --dev     |  |                   |
|                      |  | /dev/ttyACM0     |  |                   |
| control_task 30Hz    |  |                  |  |                   |
|  Process ROS2 cmds   |->| XRCE-DDS <------>|<-|                   |
|  Manual/Auto motion  |  | over USB Serial  |  |                   |
|                      |  | JTAG (COM5)      |  |                   |
| micro_ros_task       |  |                  |  |                   |
|  Pub /servo_state    |  |                  |  |                   |
|  Sub /servo_command  |  |                  |  |                   |
+----------------------+  +------------------+  +-------------------+
```

### FreeRTOS Task Architecture

| Task | Freq | Priority | Stack | Responsibility |
|------|------|----------|-------|----------------|
| perception | 10Hz | 6 (highest) | 4096 | Poll servo feedback, fault detection, write StateDB |
| control | 30Hz | 5 | 4096 | Process ROS2 command queue, execute motion/manual control |
| microros | event-driven | 4 (lowest) | 8192 | micro-ROS init, publish state, subscribe commands |

### Data Flow

**Uplink (ESP32 -> PC):**
```
perception_task reads servos -> StateDB.updateServo()
-> micro_ros_task timer callback getAllServos() -> rcl_publish()
-> /servo_state (10Hz, Int32MultiArray)
```

**Downlink (PC -> ESP32):**
```
ROS2 topic /servo_command -> micro_ros_task cmd_callback()
-> Parse ID 253/254/other -> ServoStateDB.sendCommand()
-> control_task receiveCommand() -> servo.setPosition/setTorque
```

---

## File Structure

### ESP32 Firmware (Key Files)

| File | Purpose | Edit Frequency |
|------|---------|---------------|
| main/main.cpp | Entry point + control_task + perception_task | High |
| main/micro_ros_task.cpp | micro-ROS node init and data tx/rx | Medium |
| main/servo_state_db.h/cpp | Servo state database + command queue | Low |
| main/usjt_transport.c/h | USB Serial/JTAG transport layer | Low |
| components/ds_servo/DSServo.cpp/h | DS-S009 servo protocol driver | Very Low |
| CMakeLists.txt | Build config | Very Low |
| main/CMakeLists.txt | Component registration | Very Low |
| sdkconfig | ESP-IDF project config | Low |
| build_esp.bat | Windows build script | Very Low |

### ROS2 Workspace

| File | Purpose |
|------|---------|
| ros2_ws/src/servo_msgs/ | Custom ROS2 message and service definitions |
| ros2_ws/src/servo_controller/servo_controller/servo_controller.py | Python ROS2 control node |
| ~/microros_ws/src/micro_ros_agent/ | micro-ROS Agent (PC bridge) |

---

## Core Code Details

### main.cpp - Configuration Section (lines 10-36)

All tunable parameters are at the top of the file. Change and rebuild:

```
SERVO_UART_NUM = UART_NUM_1    // Servo uses UART1
SERVO_TX_PIN = 36              // Servo TX pin
SERVO_RX_PIN = 32              // Servo RX pin
SERVO_BAUD_RATE = 1000000      // Target baud rate 1M
SERVO_FACTORY_BAUD = 115200    // Factory default baud
CONTROL_FREQ_HZ = 30           // Control loop frequency
PERCEPTION_FREQ_HZ = 10        // Perception/report frequency
SERVO_IDS[] = {1, 2, 3, 4}    // Servo ID list
```

### smart_baud_init() - Smart Baud Rate Init

The first critical startup function:

1. Scan all servo IDs at target baud rate (1M)
2. All online -> proceed directly (fast path)
3. Some offline -> scan at factory baud rate (115200)
4. Found at factory baud -> send baud rate upgrade command
5. Prompt user to power-cycle servos
6. After restart -> verify all servos online

### control_task() - 30Hz Control Loop

Core control loop, runs every ~33ms:

```
while(1) {
  1. Check emergency_stop flag
  2. Non-blocking process ROS2 command queue (receiveCommand timeout=0)
     - SET_POSITION   -> servo.setPosition()
     - SET_TORQUE     -> servo.setTorque()
     - MODE_MANUAL    -> db->setManualMode(true)
     - MODE_AUTO      -> db->setManualMode(false)
     - EMERGENCY_STOP -> stop all torque
  3. Manual mode? -> skip motion sequence
  4. Auto mode? -> execute MOTION_SERVO_N[] sequence
  5. vTaskDelayUntil next period
}
```

Key mechanisms:
- Binary semaphore (uart_mutex) protects servo bus access
- Manual/auto mode controlled via ServoStateDB._manual_mode
- ROS2 commands have priority over auto motion sequence

### Motion Sequences

Each servo has independent motion step table (MotionStep array):

```cpp
constexpr MotionStep MOTION_SERVO_1[] = {
    {2000, 500}, {1000, 500}, {3000, 800}, {1000, 300}
};
```

Each entry is {position, time_ms} - a keyframe. System cycles through steps using step_index and next_tick for timing.

### perception_task() - 10Hz Perception

Polls all servo states 10 times per second:

```
For each servo ID:
  1. getPosition(id)       // Current position
  2. getServoStatus(id)    // Fault status code
  3. (optional) getSpeed/getVoltage/getTemperature
  4. If status != 0 -> print fault details + disable that servo torque
  5. Write to StateDB for micro-ROS publishing
```

Fault status code bits:
- bit4 (0x10): Stall protection
- bit3 (0x08): Over-current protection
- bit2 (0x04): Over-temperature protection
- bit1 (0x02): Over-voltage protection
- bit0 (0x01): Under-voltage protection

### app_main() - Entry Point

```
1. Create uart_mutex (binary semaphore)
2. Call smart_baud_init() to initialize servos
3. Create 3 FreeRTOS tasks:
   - perception (priority 6)
   - control (priority 5)
   - microros (priority 4)
4. FreeRTOS scheduler takes over
```

---

## micro_ros_task.cpp - ROS2 Communication

### Initialization Flow

```
1. Register custom USB Serial/JTAG transport layer
   rmw_uros_set_custom_transport(true, NULL, open, close, write, read)
2. Loop waiting for micro_ros_agent (retry every 2 seconds)
   while(rclc_support_init != OK) { retry++; delay(2000); }
3. Create node "esp32_servo_controller"
4. Create Publisher: /servo_state (std_msgs/Int32MultiArray)
5. Create Subscriber: /servo_command (std_msgs/Int32MultiArray)
6. Create Timer: 100ms -> publish servo states every 100ms
7. Enter spin loop
```

### Command Protocol (cmd_callback)

Downlink commands use Int32MultiArray encoding as triplets:

```
[ID, ARG1, ARG2, ID, ARG1, ARG2, ...]
```

| ID | Purpose | Format | Example |
|----|---------|--------|---------|
| 1-252 | Position control | [id, position, time_ms] | [1, 1500, 500] |
| 253 | Torque control | [253, servo_id, 0=off/1=on] | [253, 255, 0] |
| 254 | Mode switch | [254, 1=manual/0=auto, 0] | [254, 1, 0] |

Use servo_id=255 for broadcast (all servos).

### State Reporting (timer_callback)

Every 100ms reads all online servo snapshots from StateDB, encodes as:
```
[id1, pos1, status1, id2, pos2, status2, id3, pos3, status3, id4, pos4, status4]
```
Publishes to /servo_state topic.

---

## servo_state_db - State Database

ServoStateDB is the firmware's "data center" - thread-safe shared state storage.

Core data structures:
- ServoSnapshot _servos[MAX_SERVO_COUNT]  // Servo state snapshot array
- QueueHandle_t _cmd_queue               // FreeRTOS command queue (depth 32)
- SemaphoreHandle_t _mutex               // State read/write mutex
- volatile bool _manual_mode             // Manual/auto mode flag
- volatile bool _emergency_stop          // Emergency stop flag

Public methods:
- updateServo()/getServo()/getAllServos() -> state read/write
- sendCommand()/receiveCommand()          -> command queue operations
- isManualMode()/setManualMode()          -> mode control

---

## usjt_transport - USB Transport Layer

Implements micro-ROS custom transport interface (uxrCustomTransport) using ESP32-P4's built-in USB Serial/JTAG peripheral.

```
- usb_serial_jtag_driver_install()   -> Install USB Serial/JTAG driver
- usb_serial_jtag_write_bytes()      -> Send XRCE-DDS frames
- usb_serial_jtag_read_bytes()       -> Receive XRCE-DDS frames
```

Configuration (sdkconfig):
- CONFIG_MICROROS_USJT_TX_BUF_SIZE = 512
- CONFIG_MICROROS_USJT_RX_BUF_SIZE = 512

Key points:
- Uses ESP32-P4's built-in USB controller (no external USB-UART chip needed)
- Baud rate: 115200 (must match agent)
- framing=true: micro-ROS handles frame synchronization

---

## DSServo - Servo Driver Library

DSServo class encapsulates the complete DS-S009 servo communication protocol.

### Packet Format

```
TX: [0xFF][0xFF][ID][LEN][CMD][PARAMS...][CHECKSUM]
RX: [0xFF][0xF5][ID][LEN][STATUS][PARAMS...][CHECKSUM]
```

### System Control Methods

- ping(id) - Check if servo is online (20ms timeout)
- setServoBaudRate(id, val) - Modify servo baud rate (requires EEPROM unlock)
- changeHostBaudRate(baud) - Modify host baud rate

### Motion Control Methods

- setTorque(id, enable) - Enable/disable torque (id=254=broadcast)
- setPosition(id, pos, ms) - Set target position and move time
- syncWritePosition(...) - Sync write (multiple servos start together)

### State Reading Methods

- getPosition(id) - Returns 0~4095, -1 on failure
- getSpeed(id) - Current speed (unit: 0.111 rpm)
- getVoltage(id) - Current voltage (unit: 0.1V)
- getTemperature(id) - Current temperature (unit: C)
- getServoStatus(id) - Last response fault status code

All multi-byte values use big-endian (MSB first).

---

## Configuration Guide

### ESP32 Firmware Configuration

Edit the configuration section at the top of main.cpp:

| Parameter | Default | Description |
|-----------|---------|-------------|
| SERVO_BAUD_RATE | 1000000 | Target servo baud rate (1M) |
| SERVO_FACTORY_BAUD | 115200 | Factory default baud rate |
| SERVO_TX_PIN | 36 | Servo UART TX pin |
| SERVO_RX_PIN | 32 | Servo UART RX pin |
| SERVO_IDS[] | {1,2,3,4} | Servo ID list |
| CONTROL_FREQ_HZ | 30 | Control loop frequency |
| PERCEPTION_FREQ_HZ | 10 | Perception/report frequency |
| READ_SPEED | false | Whether to read speed (disable for performance) |
| READ_VOLTAGE | false | Whether to read voltage |
| READ_TEMP | false | Whether to read temperature |

### Key sdkconfig Items

Run `idf.py menuconfig` for graphical configuration. Key items:

```
CONFIG_ESP_CONSOLE_UART=y          -> Console via UART0 (COM6)
CONFIG_ESP_CONSOLE_UART_NUM=0
CONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG=y
CONFIG_MICROROS_USJT_TX_BUF_SIZE=512
CONFIG_MICROROS_USJT_RX_BUF_SIZE=512
CONFIG_MICROROS_TASK_STACK_SIZE=8192
CONFIG_MICROROS_TASK_PRIO=4
CONFIG_ESPTOOLPY_FLASHSIZE="2MB"
CONFIG_ESPTOOLPY_FLASHMODE="dio"
```

### Motion Sequence Configuration

Edit MOTION_SERVO_N[] arrays in main.cpp:

```cpp
constexpr MotionStep MOTION_SERVO_1[] = {
    {position, time_ms},   // Step 1: target position, move time
    {position, time_ms},   // Step 2
    ...
};
```

- Position range: 0~4095 (maps to 0~270 deg)
- Time range: actual movement time in ms (servo auto-adjusts speed)
- Unlimited steps, system loops automatically
- If an ID has no matching table, MOTION_DEFAULT is used

---

## Build & Flash

### Method 1: VS Code (Recommended)

1. Install Espressif IDF extension
2. Ctrl+Shift+P -> ESP-IDF: Configure ESP-IDF extension
3. Select "Use Existing Setup" -> Fill in paths:
   - ESP-IDF Path: D:\eeeessspppp\v5.4.4\esp-idf
   - Tools Path: D:\222222
4. Click bottom bar hammer icon (Build)
5. Click bottom bar lightning icon (Flash) -> Select COM6

### Method 2: Command Line

Open cmd, execute in order:

```
cd /d D:\servo_1\dsservo2
set IDF_PATH=D:\eeeessspppp\v5.4.4\esp-idf
set IDF_TOOLS_PATH=d:\222222
call D:\eeeessspppp\v5.4.4\esp-idf\export.bat
d:\222222\python_env\idf5.4_py3.11_env\Scripts\python.exe D:\eeeessspppp\v5.4.4\esp-idf\tools\idf.py build
d:\222222\python_env\idf5.4_py3.11_env\Scripts\python.exe D:\eeeessspppp\v5.4.4\esp-idf\tools\idf.py -p COM6 flash
```

---

## Testing Procedure

### Four Terminals

| Terminal | Program | Action | Can Close? |
|----------|---------|--------|------------|
| cmd or VS Code | Build/Flash | idf.py -p COM6 flash | Yes after flash |
| PowerShell (Admin) | usbipd | usbipd attach --wsl --busid 2-2 | Yes after attach |
| WSL Terminal 1 | micro_ros_agent | serial --dev /dev/ttyACM0 -b 115200 | NEVER close |
| WSL Terminal 2 | ROS2 Control | ros2 topic pub ... | Use anytime |

### Startup Order (Strict)

1. Flash ESP32 first
2. PowerShell: usbipd attach --wsl --busid 2-2
3. WSL #1: Start micro_ros_agent (wait for "running... fd: 3")
4. WSL #2: Send ROS2 commands

The firmware has a built-in retry loop (every 2 sec), but starting agent first is faster.

### After Each Re-Flash

ESP32 reset during flash disconnects COM5 briefly, requiring:
```
PowerShell: usbipd attach --wsl --busid 2-2
```
Agent will auto-reconnect.

---

## ROS2 Command Reference

### Environment Setup

```
source /opt/ros/humble/setup.bash
```

### Monitoring

```
ros2 node list                           # List online nodes
ros2 topic list                          # List all topics
ros2 topic echo /servo_state             # Real-time servo state
ros2 topic hz /servo_state               # Check publish frequency
ros2 topic info /servo_state             # Topic details
```

### Servo Control Commands

```
# Single servo: servo1 -> position 1500, 500ms
ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray "{data: [1, 1500, 500]}" --once

# All to center (slow)
ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray "{data: [1, 2048, 1000, 2, 2048, 1000, 3, 2048, 1000, 4, 2048, 1000]}" --once

# All stop (torque off, limp)
ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray "{data: [253, 255, 0]}" --once

# Manual mode (stop auto sequence)
ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray "{data: [254, 1, 0]}" --once

# Auto mode (resume auto sequence)
ros2 topic pub /servo_command std_msgs/msg/Int32MultiArray "{data: [254, 0, 0]}" --once
```

### Complete Command Table

| Command | Format | Example | Notes |
|---------|--------|---------|-------|
| Position | [id, pos, time_ms] | [1, 1500, 500] | id=1, pos 1500, 500ms |
| Multi-servo | [1,1000,300,2,2000,500,...] | One message, many servos | Concatenate triplets |
| Torque off | [253, id, 0] | [253, 255, 0] | id=255=all off |
| Torque on | [253, id, 1] | [253, 1, 1] | id=1 on |
| Manual mode | [254, 1, 0] | | Stop auto motion |
| Auto mode | [254, 0, 0] | | Resume auto motion |

---

## Fault Handling

Two-level fault protection:

**Level 1: Servo hardware protection (DS-S009 built-in)**
Servo itself detects over-temp/over-current/stall/over-voltage/under-voltage, reports via status code.

**Level 2: Firmware fault handling (perception_task)**
Polls servo status codes 10 times/sec. When status != 0:
1. Prints detailed fault info (cause + servo ID)
2. Only disables torque of the faulty servo (others continue)
3. Continues monitoring all servos

**Fault Status Codes:**

| Bit | Code | Meaning | Action |
|-----|------|---------|--------|
| bit4 | 0x10 | Stall protection | Servo blocked, torque off |
| bit3 | 0x08 | Over-current | Current too high |
| bit2 | 0x04 | Over-temperature | Needs cooling |
| bit1 | 0x02 | Over-voltage | Supply voltage high |
| bit0 | 0x01 | Under-voltage | Supply voltage low |

---

## How to Modify Code

### Change Servo Count/IDs

Edit main.cpp configuration section:

```cpp
constexpr uint8_t SERVO_IDS[] = {1, 2, 3, 4, 5};  // Add ID=5
constexpr int SERVO_COUNT = sizeof(SERVO_IDS) / sizeof(SERVO_IDS[0]);  // Auto-calc
```

Then add motion sequence for new servo:

```cpp
constexpr MotionStep MOTION_SERVO_5[] = {
    {2000, 500}, {1000, 500}
};
```

And add case 5 in get_motion_table().

### Change Motion Sequence

Edit MOTION_SERVO_N[] arrays in main.cpp:

```
{position, time_ms}
position: 0~4095 (0=0deg, 4095=270deg, 2048=center)
time_ms: actual movement time
```

Steps are unlimited and loop automatically.

### Change Default Mode

Edit servo_state_db.cpp constructor:

```cpp
ServoStateDB::ServoStateDB()
    : _emergency_stop(false), _manual_mode(true)  // true=manual, false=auto
```

Current default: true (manual mode, servos don't move until commanded).

### Add New ROS2 Command

Take adding "emergency stop" command as example:

```
Step 1 - micro_ros_task.cpp cmd_callback():
  Add new ID parsing branch:
    if (id == 252) {
        sc.type = ServoCmdType::EMERGENCY_STOP;
    }

Step 2 - If command type not defined yet:
  1. servo_state_db.h: Add to ServoCmdType enum
  2. main.cpp: Add case in control_task switch
  3. micro_ros_task.cpp: Add ID->type mapping in cmd_callback
  4. If needed: Add new fields to ServoCommand struct
```

### Change Control Frequency

```cpp
#define CONTROL_FREQ_HZ    50   // Change to 50Hz (faster)
#define PERCEPTION_FREQ_HZ 20   // Change to 20Hz (faster reporting)
```

Note: Too high frequency increases servo bus load. Recommend CONTROL <= 100Hz.

### Change Baud Rate

```cpp
#define SERVO_BAUD_RATE     500000   // Change to 500K
#define SERVO_FACTORY_BAUD  115200   // Factory default unchanged
```

smart_baud_init() handles baud rate upgrade automatically.
1M is currently the max supported by DS-S009.

### Add New FreeRTOS Task

In main.cpp:

```cpp
// 1. Define task function
static void my_task(void *arg) { ... }

// 2. Create in app_main()
xTaskCreate(my_task, "my_task", 4096, NULL, 3, NULL);
//              func    name      stack  arg  prio handle
```

Higher priority number = higher priority. Existing: perception=6, control=5, microros=4.
Stack size: simple task 2048, medium 4096, ROS2 min 8192.

### Debugging Tips

1. Serial: printf() outputs to COM6, view with idf.py monitor
2. ROS2: ros2 topic echo /servo_state for real-time data
3. Agent: agent window shows detailed XRCE-DDS logs
4. Crash: monitor prints register dump and backtrace

---

## Appendix A: Servo Register Map

| Address | Name | Size | R/W | Description |
|---------|------|------|-----|-------------|
| 0x05 | ID | 1 byte | R/W | Servo ID (1-253), 254=broadcast |
| 0x1D | Torque Enable | 1 byte | R/W | 0=off, 1=on |
| 0x1E | Baud Rate | 1 byte | R/W | 1=9600, 5=115200, 9=1000000 |
| 0x2A | Target Position | 2 bytes | R/W | 0~4095, big-endian |
| 0x2C | Run Time | 2 bytes | R/W | Movement time ms, big-endian |
| 0x38 | Current Position | 2 bytes | R | 0~4095, big-endian |
| 0x3A | Current Speed | 2 bytes | R | Current speed, big-endian |
| 0x3E | Current Voltage | 1 byte | R | Voltage x0.1V |
| 0x3F | Current Temperature | 1 byte | R | Temperature in C |
| 0x30 | Lock Flag | 1 byte | R/W | 0=unlock EEPROM, 1=lock |

---

## Appendix B: Common Issues

### Servo completely unresponsive
1. Check servo power supply (6-8.4V)
2. Check UART1 wiring (TX->GPIO36, RX->GPIO32)
3. Check monitor [INIT] logs
4. Baud rate mismatch? Test with 115200 first

### idf.py not found
1. Must call export.bat first to set up environment
2. Or use VS Code ESP-IDF plugin
3. Verify IDF_PATH and IDF_TOOLS_PATH

### micro_ros_agent cannot connect
1. Verify usbipd attach succeeded (ls /dev/ttyACM0)
2. Verify agent started before ESP32
3. Firmware retries every 2 seconds, watch monitor for retry count
4. Check BUSID (may change to 2-3 etc, verify with usbipd list)

### ROS2 node not appearing
1. Verify agent log shows participant/topic/publisher/subscriber creation
2. ros2 node list to check
3. Verify ROS2 environment is sourced

### Servo over-temperature protection
1. Let servos cool (unplug 2-3 minutes)
2. Reduce motion amplitude or frequency
3. Disable unnecessary reads (READ_SPEED=false etc.)

---
*Document generated 2026-05-11*
