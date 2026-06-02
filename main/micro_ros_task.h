#pragma once

#include <stdint.h>

struct MicroRosTaskParams {
    uint8_t servo_count;
    const uint8_t *servo_ids;
};

void micro_ros_task(void *arg);
