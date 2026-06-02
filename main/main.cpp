#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "freertos/queue.h"
#include "driver/uart.h"
#include "DSServo.h"
#include "servo_types.h"
#include "micro_ros_task.h"

// ============================================================
//  配置区
// ============================================================
#define SERVO_UART_NUM      UART_NUM_1
#define SERVO_TX_PIN        20
#define SERVO_RX_PIN        21
#define SERVO_BAUD_RATE     1000000
#define SERVO_FACTORY_BAUD  115200
#define SERVO_FREQ_HZ       30

 //constexpr uint8_t SERVO_IDS[] = { 10, 11, 12, 13, 14, 15, 16, 17,
   //                               18, 19, 20, 21, 22, 23, 24, 25,
     //                              26, 27, 28, 29, 30, 31, 32, 33,
       //                            34, 35, 36, 37, 38, 39, 40 ,41};
// constexpr uint8_t SERVO_IDS[] = { 14, 20, 29, 30 };
constexpr uint8_t SERVO_IDS[] = { 1 };
constexpr int     SERVO_COUNT = sizeof(SERVO_IDS) / sizeof(SERVO_IDS[0]);

// ============================================================
//  运动序列
// ============================================================
struct MotionStep { uint16_t position; uint16_t time_ms; };
struct MotionTable { const MotionStep *steps; int count; };

constexpr MotionStep MOTION_SERVO_1[] = {
    {2000, 0}, {1000, 0}, {3000, 0}, {1000, 0},
};
constexpr MotionStep MOTION_SERVO_2[] = {
    {3000, 1000}, {500, 1500}, {2500, 1200}, {1000, 800},
};
constexpr MotionStep MOTION_SERVO_3[] = {
    {1500, 600}, {3500, 700}, {2000, 500}, {500, 900},
};
constexpr MotionStep MOTION_SERVO_4[] = {
    {2500, 400}, {500, 600}, {3000, 1000}, {1500, 500},
};
constexpr MotionStep MOTION_DEFAULT[] = { {2500, 0}, {1000, 0} };

static MotionTable get_motion_table(uint8_t id) {
    switch (id) {
        case 1:  return {MOTION_SERVO_1, 4};
        case 2:  return {MOTION_SERVO_2, 4};
        case 3:  return {MOTION_SERVO_3, 4};
        case 4:  return {MOTION_SERVO_4, 4};
        default: return {MOTION_DEFAULT, 2};
    }
}

// 舵机运动状态 (仅 servo_task 访问, 无需锁)
struct ServoMotion { uint8_t step_index; uint32_t next_tick; };

// 表情目标: 上位机 cmd_callback 写, servo_task 读
struct TrackState { uint16_t target; bool active; };
static TrackState g_track[MAX_SERVO_SLOTS + 1];

// ============================================================
//  全局变量 — 任务间通信
// ============================================================
static DSServo            g_servo;
static QueueHandle_t      g_cmd_queue;
static ServoSnapshot      g_status[MAX_SERVO_SLOTS + 1]; // ID索引: [1]..[64]
static SemaphoreHandle_t  g_status_mutex;
static volatile bool      g_manual_mode    = true;
static volatile bool      g_emergency_stop = false;

// ---- 公开接口: micro_ros_task 通过这些访问全局变量 ----
ServoSnapshot* global_get_status_buffer()   { return g_status; }
SemaphoreHandle_t global_get_status_mutex() { return g_status_mutex; }
QueueHandle_t global_get_cmd_queue()        { return g_cmd_queue; }
bool global_is_emergency_stop()             { return g_emergency_stop; }
void global_set_emergency_stop(bool s)      { g_emergency_stop = s; }
void global_set_target(uint8_t id, uint16_t pos) {
    if (id > MAX_SERVO_SLOTS) return;
    g_track[id].target = pos;
    g_track[id].active = true;
}
bool global_is_manual_mode()                { return g_manual_mode; }
void global_set_manual_mode(bool m)         { g_manual_mode = m; }
uint8_t global_get_servo_count()            { return SERVO_COUNT; }

// ============================================================
//  波特率工具
// ============================================================
static uint8_t baud_to_reg(uint32_t b) {
    switch(b) {
        case 9600:   return 1;
        case 38400:  return 2;
        case 57600:  return 3;
        case 76800:  return 4;
        case 115200: return 5;
        case 128000: return 6;
        case 250000: return 7;
        case 500000: return 8;
        case 1000000: return 9;
        default:     return 5;
    }
}

static int scan_servos(uint32_t baud, uint8_t *bitmap) {
    uart_driver_delete(SERVO_UART_NUM);
    g_servo.begin(SERVO_UART_NUM, SERVO_TX_PIN, SERVO_RX_PIN, baud);
    vTaskDelay(pdMS_TO_TICKS(300));
    int alive = 0;
    for (int i = 0; i < SERVO_COUNT; i++) {
        bool ok = (g_servo.ping(SERVO_IDS[i]) == ESP_OK);
        if (bitmap) bitmap[i] = ok ? 1 : 0;
        if (ok) alive++;
    }
    return alive;
}

static void smart_baud_init() {
    uint8_t online[SERVO_COUNT] = {0};
    bool need_power_cycle = false;

    // Step 1: 以目标波特率扫描
    printf("[初始化] 目标波特率 %d, 扫描...\n", SERVO_BAUD_RATE);
    int a = scan_servos(SERVO_BAUD_RATE, online);
    printf("[初始化] 在线: %d/%d\n", a, SERVO_COUNT);
    if (a == SERVO_COUNT) {
        printf("[初始化] 全部就绪\n\n");
        return;
    }

    // Step 2: 遍历所有已知波特率, 找到离线的舵机并改到目标波特率
    uint32_t known_bauds[] = {
        SERVO_FACTORY_BAUD, 1000000, 115200,
        9600, 38400, 57600, 76800, 128000, 250000, 500000
    };

    for (uint32_t try_b : known_bauds) {
        if (try_b == (uint32_t)SERVO_BAUD_RATE) continue;

        uint8_t found[SERVO_COUNT] = {0};
        int n = scan_servos(try_b, found);
        if (n == 0) continue;

        printf("[初始化] 波特率 %d 发现 %d 个舵机\n", (int)try_b, n);

        uint8_t bv = baud_to_reg(SERVO_BAUD_RATE);
        for (int i = 0; i < SERVO_COUNT; i++) {
            if (online[i]) continue;
            if (!found[i]) continue;
            printf("[初始化] 舵机 %d: %d -> %d\n",
                   SERVO_IDS[i], (int)try_b, SERVO_BAUD_RATE);
            g_servo.setServoBaudRate(SERVO_IDS[i], bv);
            vTaskDelay(pdMS_TO_TICKS(50));
            online[i] = 1;
            need_power_cycle = true;
        }

        // 全部找到了就停
        int remain = 0;
        for (int i = 0; i < SERVO_COUNT; i++)
            if (!online[i]) remain++;
        if (remain == 0) break;
    }

    // 还有找不到的
    int remain = 0;
    for (int i = 0; i < SERVO_COUNT; i++)
        if (!online[i]) remain++;
    if (remain > 0) {
        printf("[初始化] %d 个舵机在所有波特率下无响应, 检查接线/电源\n", remain);
        for (int i = 0; i < SERVO_COUNT; i++)
            if (!online[i]) printf("[初始化]   舵机 %d 无响应\n", SERVO_IDS[i]);
    }

    if (!need_power_cycle) {
        scan_servos(SERVO_BAUD_RATE, nullptr);
        return;
    }

    // Step 3: 等待断电重启
    printf("[初始化] ========================================\n");
    printf("[初始化] 波特率已修改, 请给舵机断电再上电!\n");
    printf("[初始化] 等待重启中(每2秒确认一次)...\n");
    printf("[初始化] ========================================\n");

    while (1) {
        vTaskDelay(pdMS_TO_TICKS(2000));
        g_servo.changeHostBaudRate(SERVO_BAUD_RATE);
        vTaskDelay(pdMS_TO_TICKS(300));

        int alive = scan_servos(SERVO_BAUD_RATE, online);
        printf("[初始化] 扫描: %d/%d 在线\n", alive, SERVO_COUNT);

        if (alive == SERVO_COUNT) {
            printf("[初始化] 全部就绪!\n\n");
            return;
        }
        printf("[初始化] 还有 %d 个离线, 继续等待...\n",
               SERVO_COUNT - alive);
    }
}

// ============================================================
//  批量读取所有舵机 (FeedBack 逐个读, 经验证可靠)
// ============================================================
static void read_all_servos(ServoSnapshot *dst, const uint8_t *ids, int count) {
    for (int i = 0; i < count; i++) {
        uint8_t id = ids[i];

        bool ok = (g_servo.FeedBack(id) == ESP_OK);
        if (ok) {
            dst[id].id          = id;
            dst[id].position    = g_servo.ReadPos(id);
            dst[id].speed       = g_servo.ReadSpeed(id);
            dst[id].voltage     = g_servo.ReadVoltage(id);
            dst[id].temperature = g_servo.ReadTemper(id);
            dst[id].current     = g_servo.ReadCurrent(id);
            dst[id].load        = g_servo.ReadLoad(id);
            dst[id].status      = g_servo.getServoStatus(id);
            dst[id].valid       = true;
        } else {
            dst[id].id     = id;
            dst[id].valid  = false;
            dst[id].status = OFFLINE_STATUS;
        }

        vTaskDelay(pdMS_TO_TICKS(1));  // 1ms间隔, 减少感知阻塞
    }
}

// ============================================================
//  servo_task — 控制(30Hz) + 感知(10Hz)
// ============================================================
static void servo_task(void *arg) {
    (void)arg;

    // ---- 初始化: 开启扭矩 ----
    for (int i = 0; i < SERVO_COUNT; i++)
        g_servo.setTorque(SERVO_IDS[i], true);

    // ---- 初始化: 运动状态 ----
    ServoMotion g_motion[SERVO_COUNT] = {};

    // ---- 初始化: 所有64个状态槽标记为离线 ----
    xSemaphoreTake(g_status_mutex, portMAX_DELAY);
    for (int i = 1; i <= MAX_SERVO_SLOTS; i++) {
        g_status[i].id     = (uint8_t)i;
        g_status[i].valid  = false;
        g_status[i].status = OFFLINE_STATUS;
    }
    xSemaphoreGive(g_status_mutex);

    printf("[舵机] 扭矩开启, 30Hz控制 + 10Hz批量感知\n");

    TickType_t last_wake = xTaskGetTickCount();
    const TickType_t period = pdMS_TO_TICKS(1000 / SERVO_FREQ_HZ);
    uint32_t tick = 0;
    uint8_t last_status[MAX_SERVO_SLOTS + 1] = {0};

    // 启动时先读一轮
    {
        ServoSnapshot pre[MAX_SERVO_SLOTS + 1] = {};
        read_all_servos(pre, SERVO_IDS, SERVO_COUNT);
        xSemaphoreTake(g_status_mutex, portMAX_DELAY);
        memcpy(g_status, pre, sizeof(pre));
        xSemaphoreGive(g_status_mutex);
    }

    while (1) {
        // ============ 队列指令 ============
        ServoCommand cmd;
        while (xQueueReceive(g_cmd_queue, &cmd, 0) == pdTRUE) {
            switch (cmd.type) {
            case ServoCmdType::SET_POSITION:
                g_servo.setPosition(cmd.id, cmd.position, cmd.time_ms);
                for (int s = 0; s < SERVO_COUNT; s++) {
                    if (SERVO_IDS[s] == cmd.id) {
                        g_motion[s].next_tick = tick + 15;  // 500ms冷却, 不是33秒
                        break;
                    }
                }
                break;

            case ServoCmdType::SET_TORQUE:
                if (cmd.id == DS_BROADCAST_ID) {
                    for (int s = 0; s < SERVO_COUNT; s++)
                        g_servo.setTorque(SERVO_IDS[s], cmd.torque_enable);
                } else {
                    g_servo.setTorque(cmd.id, cmd.torque_enable);
                }
                break;

            case ServoCmdType::EMERGENCY_STOP:
                g_emergency_stop = true;
                printf("[控制] 紧急停止\n");
                break;

            case ServoCmdType::EMERGENCY_RECOVER:
                g_emergency_stop = false;
                printf("[控制] 紧急恢复\n");
                break;

            case ServoCmdType::PING: {
                bool alive = (g_servo.ping(cmd.id) == ESP_OK);
                printf("[控制] Ping 舵机%d: %s\n", cmd.id, alive ? "在线" : "无响应");
                break;
            }

            case ServoCmdType::MODE_MANUAL:
                g_manual_mode = true;
                printf("[控制] 切换为手动模式\n");
                break;

            case ServoCmdType::MODE_AUTO:
                g_manual_mode = false;
                printf("[控制] 切换为自动模式\n");
                break;

            case ServoCmdType::CALIBRATE:
                g_servo.calibrateOffset(cmd.id);
                break;

            case ServoCmdType::RESET:
                g_servo.reset(cmd.id);
                break;

            case ServoCmdType::WHEEL_MODE:
                if (cmd.id == DS_BROADCAST_ID) {
                    for (int s = 0; s < SERVO_COUNT; s++)
                        g_servo.WheelMode(SERVO_IDS[s]);
                } else {
                    g_servo.WheelMode(cmd.id);
                }
                break;

            case ServoCmdType::SERVO_MODE:
                if (cmd.id == DS_BROADCAST_ID) {
                    for (int s = 0; s < SERVO_COUNT; s++)
                        g_servo.ServoMode(SERVO_IDS[s]);
                } else {
                    g_servo.ServoMode(cmd.id);
                }
                break;

            case ServoCmdType::WRITE_SPEED:
                if (cmd.id == DS_BROADCAST_ID) {
                    for (int s = 0; s < SERVO_COUNT; s++)
                        g_servo.WriteSpe(SERVO_IDS[s], (int16_t)cmd.position, (uint8_t)cmd.time_ms);
                } else {
                    g_servo.WriteSpe(cmd.id, (int16_t)cmd.position, (uint8_t)cmd.time_ms);
                }
                break;

            case ServoCmdType::WRITE_BYTE:
                g_servo.writeByte(cmd.id,
                                  (uint8_t)(cmd.position >> 8),
                                  (uint8_t)(cmd.position & 0xFF));
                break;

            case ServoCmdType::UNLOCK_EPROM:
                g_servo.unLockEprom(cmd.id);
                break;

            case ServoCmdType::LOCK_EPROM:
                g_servo.LockEprom(cmd.id);
                break;

            case ServoCmdType::ACTION:
                g_servo.action();
                break;

            case ServoCmdType::SET_POSITION_ASYNC:
                g_servo.setPositionAsync(cmd.id, cmd.position, cmd.time_ms);
                break;

            case ServoCmdType::FEEDBACK: {
                bool ok = (g_servo.FeedBack(cmd.id) == ESP_OK);
                if (ok) {
                    int16_t p = g_servo.ReadPos(cmd.id);
                    int16_t s = g_servo.ReadSpeed(cmd.id);
                    int16_t v = g_servo.ReadVoltage(cmd.id);
                    int16_t t = g_servo.ReadTemper(cmd.id);
                    int16_t c = g_servo.ReadCurrent(cmd.id);
                    uint8_t st = g_servo.getServoStatus(cmd.id);
                    printf("[查询] 舵机%d 位置:%d 速度:%d 电压:%.1fV 温度:%dC 电流:%dmA 状态:0x%02X\n",
                           cmd.id, p, s, v / 10.0f, t, c, st);
                } else {
                    printf("[查询] 舵机%d 读取失败\n", cmd.id);
                }
                break;
            }

            case ServoCmdType::SPEED_ADJ:
                g_servo.setSpeedAdj(cmd.id, cmd.position);
                break;

            default:
                break;
            }
        }

        // ============ Track: 上位机直写帧 ============
        for (int i = 0; i < SERVO_COUNT; i++) {
            uint8_t id = SERVO_IDS[i];
            TrackState &t = g_track[id];
            if (!t.active) continue;
            g_servo.setPosition(id, t.target, 40);
            t.active = false;
        }

        // ============ 自动运动 (仅 AUTO 模式) ============
        if (!g_manual_mode && !g_emergency_stop) {
            for (int i = 0; i < SERVO_COUNT; i++) {
                auto &st = g_motion[i];
                if (tick < st.next_tick) continue;
                uint8_t id = SERVO_IDS[i];
                MotionTable mt = get_motion_table(id);
                const auto &step = mt.steps[st.step_index];
                g_servo.setPosition(id, step.position, step.time_ms);
                uint32_t dt = (step.time_ms * SERVO_FREQ_HZ) / 1000;
                if (dt == 0) dt = 1;
                st.next_tick = tick + dt;
                st.step_index = (st.step_index + 1) % mt.count;
            }
        }

        // ============ 感知: 手动查询模式 ============
        if (false) {  // tick % 3 == 0 — 关闭自动感知, 手动发251查询
            ServoSnapshot local[MAX_SERVO_SLOTS + 1] = {};
            read_all_servos(local, SERVO_IDS, SERVO_COUNT);

            xSemaphoreTake(g_status_mutex, portMAX_DELAY);
            memcpy(g_status, local, sizeof(local));
            xSemaphoreGive(g_status_mutex);

            for (int i = 0; i < SERVO_COUNT; i++) {
                uint8_t id = SERVO_IDS[i];
                uint8_t st = local[id].status;
                if (st != last_status[id]) {
                    if (st == 0) {
                        printf("[状态] 舵机%d 恢复正常\n", id);
                    } else if (st == OFFLINE_STATUS) {
                        printf("[状态] 舵机%d 离线\n", id);
                    } else {
                        printf("[状态] 舵机%d 异常(0x%02X)\n", id, st);
                    }
                    last_status[id] = st;
                }
                if (st != 0 && st != OFFLINE_STATUS) {
                    g_emergency_stop = true;
                }
            }
        }

        tick++;
        vTaskDelayUntil(&last_wake, period);
    }
}


// ============================================================
//  app_main
// ============================================================
extern "C" void app_main(void) {
    printf("\n===== ESP32-P4 舵机控制器 v2 =====\n");

    g_cmd_queue    = xQueueCreate(CMD_QUEUE_LENGTH, sizeof(ServoCommand));
    g_status_mutex = xSemaphoreCreateMutex();

    smart_baud_init();

    MicroRosTaskParams microros_params = {};
    microros_params.servo_count = SERVO_COUNT;
    microros_params.servo_ids   = SERVO_IDS;

    xTaskCreate(servo_task,     "servo",   4096, NULL,                6, NULL);
    xTaskCreate(micro_ros_task, "microros", 8192, &microros_params,   4, NULL);

    printf("[主程序] 任务已创建\n");
}
