#include "edge_protocol.h"
#include <string.h>

uint16_t edge_crc16_ccitt(const uint8_t *data, size_t len) {
    uint16_t crc = 0xFFFFU;
    for (size_t i = 0; i < len; ++i) {
        crc ^= (uint16_t)data[i] << 8;
        for (int b = 0; b < 8; ++b) {
            if (crc & 0x8000U) {
                crc = (uint16_t)((crc << 1) ^ 0x1021U);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return crc;
}

size_t edge_encode_frame(
    uint16_t opcode,
    const uint8_t *payload,
    uint8_t plen,
    uint8_t *out_buf,
    size_t out_cap
) {
    size_t total = 3U + (size_t)plen + 2U;
    if (out_buf == NULL || out_cap < total) {
        return 0U;
    }
    out_buf[0] = (uint8_t)(opcode >> 8);
    out_buf[1] = (uint8_t)(opcode & 0xFFU);
    out_buf[2] = plen;
    if (plen > 0U && payload != NULL) {
        memcpy(&out_buf[3], payload, plen);
    }
    uint16_t crc = edge_crc16_ccitt(out_buf, 3U + (size_t)plen);
    out_buf[3U + plen] = (uint8_t)(crc >> 8);
    out_buf[4U + plen] = (uint8_t)(crc & 0xFFU);
    return total;
}

edge_status_t edge_dispatch_frame(
    edge_device_state_t *state,
    const uint8_t *frame,
    size_t frame_len
) {
    if (state == NULL || frame == NULL || frame_len < 5U) {
        return EDGE_ERR_LEN;
    }
    uint16_t opcode = (uint16_t)(((uint16_t)frame[0] << 8) | (uint16_t)frame[1]);
    uint8_t plen = frame[2];
    if (frame_len != 3U + (size_t)plen + 2U) {
        return EDGE_ERR_LEN;
    }

    uint16_t expected_crc = edge_crc16_ccitt(frame, 3U + (size_t)plen);
    uint16_t actual_crc = (uint16_t)(((uint16_t)frame[3U + plen] << 8) | (uint16_t)frame[4U + plen]);
    if (expected_crc != actual_crc) {
        return EDGE_ERR_CRC;
    }

    const uint8_t *payload = &frame[3];
    switch (opcode) {
        case EDGE_OP_PDM_GAIN_L:
        case EDGE_OP_PDM_GAIN_R: {
            if (plen != 1U) {
                return EDGE_ERR_LEN;
            }
            uint8_t clamped = payload[0] > 80U ? 80U : payload[0];
            if (opcode == EDGE_OP_PDM_GAIN_L) {
                state->pdm_gain_l = clamped;
            } else {
                state->pdm_gain_r = clamped;
            }
            return EDGE_OK;
        }
        case EDGE_OP_RGB_LED: {
            if (plen != 5U) {
                return EDGE_ERR_LEN;
            }
            if (payload[3] > 4U || payload[4] < 1U || payload[4] > 100U) {
                return EDGE_ERR_RANGE;
            }
            state->led_rgb[0] = payload[0];
            state->led_rgb[1] = payload[1];
            state->led_rgb[2] = payload[2];
            state->led_pattern = payload[3];
            state->led_period_ds = payload[4];
            return EDGE_OK;
        }
        case EDGE_OP_STREAM_MODE: {
            if (plen != 1U || payload[0] > 1U) {
                return EDGE_ERR_RANGE;
            }
            state->stream_mode = payload[0];
            return EDGE_OK;
        }
        case EDGE_OP_GUARD_RESET: {
            /* Destructive reset requires exact 4-byte "RST1" magic guard */
            static const uint8_t kMagic[4] = {'R', 'S', 'T', '1'};
            if (plen != 4U || memcmp(payload, kMagic, 4U) != 0) {
                return EDGE_ERR_GUARD_BLOCKED;
            }
            state->reset_count += 1U;
            state->pdm_gain_l = 40U;
            state->pdm_gain_r = 40U;
            return EDGE_OK;
        }
        default:
            return EDGE_ERR_OPCODE;
    }
}
