#include "uart_transport.h"
#include "driver/uart.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define UART_TRANSPORT_NUM    UART_NUM_0
#define UART_TRANSPORT_BAUD   115200
#define UART_TX_PIN           43
#define UART_RX_PIN           44
#define UART_BUF_SIZE         2048

bool uart_transport_open(struct uxrCustomTransport *transport) {
    uart_config_t uart_config = {
        .baud_rate = UART_TRANSPORT_BAUD,
        .data_bits = UART_DATA_8_BITS,
        .parity    = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    esp_err_t err = uart_param_config(UART_TRANSPORT_NUM, &uart_config);
    if (err != ESP_OK) return false;

    err = uart_set_pin(UART_TRANSPORT_NUM, UART_TX_PIN, UART_RX_PIN,
                       UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
    if (err != ESP_OK) return false;

    err = uart_driver_install(UART_TRANSPORT_NUM, UART_BUF_SIZE, UART_BUF_SIZE,
                              0, NULL, 0);
    return err == ESP_OK;
}

bool uart_transport_close(struct uxrCustomTransport *transport) {
    return uart_driver_delete(UART_TRANSPORT_NUM) == ESP_OK;
}

size_t uart_transport_write(struct uxrCustomTransport *transport, const uint8_t *buf,
                             size_t len, uint8_t *err) {
    int written = uart_write_bytes(UART_TRANSPORT_NUM, (const char *)buf, len);
    if (written <= 0) {
        if (err) *err = 1;
        return 0;
    }
    return (size_t)written;
}

size_t uart_transport_read(struct uxrCustomTransport *transport, uint8_t *buf,
                            size_t len, int timeout, uint8_t *err) {
    int rd = uart_read_bytes(UART_TRANSPORT_NUM, buf, (int)len, pdMS_TO_TICKS(timeout));
    if (rd <= 0) {
        if (err) *err = 1;
        return 0;
    }
    return (size_t)rd;
}
