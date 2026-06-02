#pragma once
#include <stdint.h>

#define MAX_SERVO_SLOTS   64    // Support up to 64 servo IDs (1-based)
#define DS_BROADCAST_ID   254
#define CMD_QUEUE_LENGTH  16
#define OFFLINE_STATUS    0xFF  // Marker: servo not connected

struct ServoSnapshot {
    uint8_t  id;
    int16_t  position;      // 0-4095
    int16_t  speed;         // deg/s
    int16_t  voltage;       // 0.1V units
    int16_t  temperature;   // C
    int16_t  current;       // mA
    int16_t  load;          // reserved, set to 0
    uint8_t  status;        // Error flags (0=normal, bits=errors per v4.01), 0xFF=offline
    bool     valid;         // true if last read succeeded
};

enum class ServoCmdType {
    SET_POSITION, SET_TORQUE, EMERGENCY_STOP, EMERGENCY_RECOVER,
    PING, MODE_MANUAL, MODE_AUTO, CALIBRATE, RESET,
    WHEEL_MODE, SERVO_MODE, WRITE_SPEED, WRITE_BYTE,
    UNLOCK_EPROM, LOCK_EPROM, ACTION, SET_POSITION_ASYNC,
    FEEDBACK, SPEED_ADJ,
};

struct ServoCommand {
    ServoCmdType type;
    uint8_t  id;
    uint16_t position;
    uint16_t time_ms;
    bool     torque_enable;
};
