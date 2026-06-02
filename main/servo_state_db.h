#pragma once

#include <stdint.h>
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/queue.h"

#define MAX_SERVO_COUNT      64
#define CMD_QUEUE_LENGTH     32

struct ServoSnapshot {
    uint8_t  id;
    int16_t  position;
    int16_t  speed;
    int16_t  voltage;
    int16_t  temperature;
    int16_t  current;
    int16_t  load;
    uint8_t  status;
    bool     valid;
};

enum class ServoCmdType {
    SET_POSITION,
    SET_TORQUE,
    EMERGENCY_STOP,
    EMERGENCY_RECOVER,
    SYNC_WRITE_POSITION,
    PING,
    MODE_MANUAL,
    MODE_AUTO,
    CALIBRATE,
    RESET,
    WHEEL_MODE,
    SERVO_MODE,
    WRITE_SPEED,
    WRITE_BYTE,
    UNLOCK_EPROM,
    LOCK_EPROM,
    ACTION,
    SET_POSITION_ASYNC,
    FEEDBACK,
    SPEED_ADJ,       // 舵机模式调速 (0x41, 0-100)
};

struct ServoCommand {
    ServoCmdType type;
    uint8_t  id;
    uint16_t position;
    uint16_t time_ms;
    bool     torque_enable;
    // Sync write fields
    uint8_t  sync_ids[MAX_SERVO_COUNT];
    uint16_t sync_positions[MAX_SERVO_COUNT];
    uint16_t sync_times[MAX_SERVO_COUNT];
    uint8_t  sync_count;
};

class ServoStateDB {
public:
    ServoStateDB();
    ~ServoStateDB() = default;

    void updateServo(uint8_t id, int16_t pos, int16_t speed,
                     int16_t volt, int16_t temp, int16_t cur,
                     int16_t load, uint8_t status, bool valid);

    ServoSnapshot getServo(uint8_t id);
    int getAllServos(ServoSnapshot *out, int max_count);

    bool sendCommand(const ServoCommand &cmd);
    bool receiveCommand(ServoCommand *cmd, TickType_t timeout = 0);

    bool isEmergencyStop() const;
    void setEmergencyStop(bool stop);

    bool isManualMode() const;
    void setManualMode(bool manual);

private:
    ServoSnapshot _servos[MAX_SERVO_COUNT];
    SemaphoreHandle_t _mutex;
    QueueHandle_t _cmd_queue;
    volatile bool _emergency_stop;
    volatile bool _manual_mode;
};
