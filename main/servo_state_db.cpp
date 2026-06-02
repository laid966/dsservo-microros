#include "servo_state_db.h"
#include <string.h>

ServoStateDB::ServoStateDB()
    : _emergency_stop(false), _manual_mode(true)
{
    memset(_servos, 0, sizeof(_servos));
    _mutex = xSemaphoreCreateMutex();
    _cmd_queue = xQueueCreate(CMD_QUEUE_LENGTH, sizeof(ServoCommand));
}

void ServoStateDB::updateServo(uint8_t id, int16_t pos, int16_t speed,
                                int16_t volt, int16_t temp, int16_t cur,
                                int16_t load, uint8_t st, bool valid)
{
    xSemaphoreTake(_mutex, portMAX_DELAY);
    if (id < MAX_SERVO_COUNT) {
        _servos[id].id = id;
        _servos[id].position = pos;
        _servos[id].speed = speed;
        _servos[id].voltage = volt;
        _servos[id].temperature = temp;
        _servos[id].current = cur;
        _servos[id].load = load;
        _servos[id].status = st;
        _servos[id].valid = valid;
    }
    xSemaphoreGive(_mutex);
}

ServoSnapshot ServoStateDB::getServo(uint8_t id)
{
    ServoSnapshot snap = {};
    xSemaphoreTake(_mutex, portMAX_DELAY);
    if (id < MAX_SERVO_COUNT) {
        snap = _servos[id];
    }
    xSemaphoreGive(_mutex);
    return snap;
}

int ServoStateDB::getAllServos(ServoSnapshot *out, int max_count)
{
    int count = 0;
    xSemaphoreTake(_mutex, portMAX_DELAY);
    for (int i = 0; i < MAX_SERVO_COUNT && count < max_count; i++) {
        if (_servos[i].valid) {
            out[count++] = _servos[i];
        }
    }
    xSemaphoreGive(_mutex);
    return count;
}

bool ServoStateDB::sendCommand(const ServoCommand &cmd)
{
    return xQueueSend(_cmd_queue, &cmd, 0) == pdTRUE;
}

bool ServoStateDB::receiveCommand(ServoCommand *cmd, TickType_t timeout)
{
    return xQueueReceive(_cmd_queue, cmd, timeout) == pdTRUE;
}

bool ServoStateDB::isEmergencyStop() const
{
    return _emergency_stop;
}

void ServoStateDB::setEmergencyStop(bool stop)
{
    _emergency_stop = stop;
}

bool ServoStateDB::isManualMode() const
{
    return _manual_mode;
}

void ServoStateDB::setManualMode(bool manual)
{
    _manual_mode = manual;
}
