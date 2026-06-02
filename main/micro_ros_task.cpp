#include "micro_ros_task.h"
#include "servo_types.h"
#include "usjt_transport.h"

#include <stdio.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "freertos/queue.h"
#include <rcl/rcl.h>
#include <rcl/error_handling.h>
#include <rclc/rclc.h>
#include <rclc/executor.h>
#include <rmw_microros/custom_transport.h>
#include <servo_msgs/msg/servo_state.h>    // ServoState msg (named fields!)

// ============================================================
//  Global accessors (defined in main.cpp)
// ============================================================
extern ServoSnapshot*      global_get_status_buffer();
extern SemaphoreHandle_t   global_get_status_mutex();
extern QueueHandle_t       global_get_cmd_queue();
extern bool                global_is_emergency_stop();
extern void                global_set_emergency_stop(bool s);
extern bool                global_is_manual_mode();
extern void                global_set_manual_mode(bool m);
extern void                global_set_target(uint8_t id, uint16_t pos);

// ============================================================
//  Wire protocol — command (host -> ESP):
//    1-250 = SET_POSITION: [servo_id, pos, time_ms] triplets
//    251 = FEEDBACK,  252 = CALIBRATE, 253 = SET_TORQUE, 254 = MODE
//    255 = PING,      256 = RESET,     257 = WHEEL_MODE,  258 = SERVO_MODE
//    259 = WRITE_SPEED, 260 = WRITE_BYTE, 261 = UNLOCK_EPROM
//    262 = LOCK_EPROM, 263 = ACTION, 264 = SET_POSITION_ASYNC
//    265 = FEEDBACK,  266 = SPEED_ADJ
//  State (ESP -> host): servo_msgs/ServoState[] sequence, 64 entries
// ============================================================

static MicroRosTaskParams *g_params;

static rcl_publisher_t           state_pub;
static rcl_subscription_t        cmd_sub;
static rclc_executor_t           rclc_executor;
static rclc_support_t            support;
static rcl_allocator_t           allocator;
static rcl_node_t                node;
static rcl_timer_t               timer;

// State: single ServoState msg, published per servo
static servo_msgs__msg__ServoState state_msg;

// Command: std_msgs Int32MultiArray for wire compatibility
#include <std_msgs/msg/int32_multi_array.h>
static std_msgs__msg__Int32MultiArray cmd_msg;

// ---- Command callback ----

static void cmd_callback(const void *msgin)
{
    const auto *msg = (const std_msgs__msg__Int32MultiArray *)msgin;
    if (msg->data.size < 3) return;

    int32_t first = msg->data.data[0];

    if (first >= 1 && first <= 250) {
        for (size_t i = 0; i + 2 < msg->data.size; i += 3) {
            uint8_t  sid = (uint8_t)msg->data.data[i];
            uint16_t pos = (uint16_t)msg->data.data[i + 1];
            uint16_t ms  = (uint16_t)msg->data.data[i + 2];

            if (ms == 0) {
                global_set_target(sid, pos);
            } else {
                ServoCommand sc;
                sc.type = ServoCmdType::SET_POSITION;
                sc.id = sid; sc.position = pos; sc.time_ms = ms;
                if (xQueueSend(global_get_cmd_queue(), &sc, 0) != pdTRUE) {
                    printf("[指令] 队列满, 丢弃位置指令: id=%d pos=%d time=%d\n", sid, pos, ms);
                }
            }
        }
        return;
    }

    ServoCommand sc = {};
    int32_t cmd_id  = first;
    int32_t srv_id  = msg->data.data[1];
    int32_t value   = msg->data.data[2];

    switch (cmd_id) {
    case 251: sc.type = ServoCmdType::FEEDBACK;  sc.id = (uint8_t)srv_id; break;
    case 252: sc.type = ServoCmdType::CALIBRATE; sc.id = (uint8_t)srv_id; break;
    case 253:
        sc.type = ServoCmdType::SET_TORQUE;
        sc.id = (uint8_t)srv_id;
        sc.torque_enable = (value != 0);
        break;
    case 254:
        global_set_manual_mode(srv_id != 0);
        printf("[指令] %s模式\n", srv_id ? "手动" : "自动");
        return;
    case 255: sc.type = ServoCmdType::PING;       sc.id = (uint8_t)srv_id; break;
    case 256: sc.type = ServoCmdType::RESET;      sc.id = (uint8_t)srv_id; break;
    case 257:
        sc.type = ServoCmdType::WHEEL_MODE;
        sc.id = (srv_id == 254) ? DS_BROADCAST_ID : (uint8_t)srv_id;
        break;
    case 258:
        sc.type = ServoCmdType::SERVO_MODE;
        sc.id = (srv_id == 254) ? DS_BROADCAST_ID : (uint8_t)srv_id;
        break;
    case 259:
        sc.type = ServoCmdType::WRITE_SPEED;
        sc.id = (srv_id == 254) ? DS_BROADCAST_ID : (uint8_t)srv_id;
        sc.position = (uint16_t)value;
        sc.time_ms = (msg->data.size > 3) ? (uint16_t)msg->data.data[3] : 50;
        break;
    case 260:
        sc.type = ServoCmdType::WRITE_BYTE; sc.id = (uint8_t)srv_id;
        if (msg->data.size > 3)
            sc.position = ((uint16_t)value << 8) | ((uint16_t)msg->data.data[3] & 0xFF);
        break;
    case 261: sc.type = ServoCmdType::UNLOCK_EPROM; sc.id = (uint8_t)srv_id; break;
    case 262: sc.type = ServoCmdType::LOCK_EPROM;   sc.id = (uint8_t)srv_id; break;
    case 263: sc.type = ServoCmdType::ACTION; break;
    case 264:
        sc.type = ServoCmdType::SET_POSITION_ASYNC;
        sc.id = (uint8_t)srv_id; sc.position = (uint16_t)value;
        sc.time_ms = (msg->data.size > 3) ? (uint16_t)msg->data.data[3] : 500;
        break;
    case 265: sc.type = ServoCmdType::FEEDBACK;  sc.id = (uint8_t)srv_id; break;
    case 266:
        sc.type = ServoCmdType::SPEED_ADJ;
        sc.id = (uint8_t)srv_id; sc.position = (uint16_t)value;
        break;
    default: return;
    }

    if (xQueueSend(global_get_cmd_queue(), &sc, 0) != pdTRUE) {
        printf("[指令] 队列满, 丢弃指令: type=%d id=%d\n", (int)sc.type, sc.id);
    }
}

// ---- Timer callback: publish ServoState[] sequence at 10Hz ----

static void timer_callback(rcl_timer_t *t, int64_t last)
{
    (void)t; (void)last;

    if (xSemaphoreTake(global_get_status_mutex(), pdMS_TO_TICKS(5)) != pdTRUE)
        return;

    ServoSnapshot *buf = global_get_status_buffer();

    for (int id = 1; id <= MAX_SERVO_SLOTS; id++) {
        if (!buf[id].valid) continue;

        state_msg.id          = buf[id].id;
        state_msg.position    = buf[id].position;
        state_msg.speed       = buf[id].speed;
        state_msg.voltage     = buf[id].voltage;
        state_msg.temperature = buf[id].temperature;
        state_msg.status      = buf[id].status;

        rcl_publish(&state_pub, &state_msg, NULL);
    }

    xSemaphoreGive(global_get_status_mutex());
}

// ---- Task entry ----

void micro_ros_task(void *arg)
{
    g_params = (MicroRosTaskParams *)arg;

    rmw_uros_set_custom_transport(
        true, NULL,
        usjt_transport_open, usjt_transport_close,
        usjt_transport_write, usjt_transport_read);

    allocator = rcl_get_default_allocator();

    printf("[通信] 等待上位机连接...\n");
    while (rclc_support_init(&support, 0, NULL, &allocator) != RCL_RET_OK)
        vTaskDelay(pdMS_TO_TICKS(2000));
    printf("[通信] 已连接到上位机\n");

    if (rclc_node_init_default(&node, "esp32_servo", "", &support) != RCL_RET_OK) {
        printf("[通信] 节点初始化失败\n");
        vTaskDelete(NULL); return;
    }

    // Publisher: servo_msgs/ServoState sequence
    rclc_publisher_init_default(
        &state_pub, &node,
        ROSIDL_GET_MSG_TYPE_SUPPORT(servo_msgs, msg, ServoState),
        "servo_state");

    // Subscriber: Int32MultiArray for wire compatibility
    cmd_msg.data.capacity = 128;
    cmd_msg.data.size = 0;
    cmd_msg.data.data = (int32_t *)calloc(128, sizeof(int32_t));
    rclc_subscription_init_default(
        &cmd_sub, &node,
        ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Int32MultiArray),
        "servo_command");

    // Allocate single ServoState message
    servo_msgs__msg__ServoState__init(&state_msg);

    rclc_executor_init(&rclc_executor, &support.context, 4, &allocator);
    rclc_executor_add_subscription(&rclc_executor, &cmd_sub, &cmd_msg,
                                    cmd_callback, ON_NEW_DATA);
    rclc_timer_init_default(&timer, &support, RCL_MS_TO_NS(100), timer_callback);
    rclc_executor_add_timer(&rclc_executor, &timer);

    printf("[通信] 就绪 — 发布 servo_msgs/ServoState[64] @ 10Hz\n");

    while (1) {
        rclc_executor_spin_some(&rclc_executor, RCL_MS_TO_NS(100));
    }
}
