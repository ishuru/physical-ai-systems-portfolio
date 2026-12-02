#ifndef EDGE_PROTOCOL_H
#define EDGE_PROTOCOL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define EDGE_OP_PDM_GAIN_L   0xC00CU
#define EDGE_OP_PDM_GAIN_R   0xC00DU
#define EDGE_OP_GUARD_RESET  0xC010U
#define EDGE_OP_RGB_LED      0xC020U
#define EDGE_OP_STREAM_MODE  0xC022U

typedef enum {
    EDGE_OK = 0,
    EDGE_ERR_LEN = -1,
    EDGE_ERR_CRC = -2,
    EDGE_ERR_OPCODE = -3,
    EDGE_ERR_GUARD_BLOCKED = -4,
    EDGE_ERR_RANGE = -5
} edge_status_t;

typedef struct {
    uint8_t pdm_gain_l;
    uint8_t pdm_gain_r;
    uint8_t led_rgb[3];
    uint8_t led_pattern;
    uint8_t led_period_ds;
    uint8_t stream_mode;
    uint32_t reset_count;
} edge_device_state_t;

uint16_t edge_crc16_ccitt(const uint8_t *data, size_t len);
size_t edge_encode_frame(uint16_t opcode, const uint8_t *payload, uint8_t plen, uint8_t *out_buf, size_t out_cap);
edge_status_t edge_dispatch_frame(edge_device_state_t *state, const uint8_t *frame, size_t frame_len);

#endif
