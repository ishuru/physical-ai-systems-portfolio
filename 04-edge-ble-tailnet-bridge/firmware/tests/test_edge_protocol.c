#define _POSIX_C_SOURCE 199309L
#include "../src/edge_protocol.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static int cmp_u64(const void *a, const void *b) {
    uint64_t va = *(const uint64_t *)a;
    uint64_t vb = *(const uint64_t *)b;
    return (va > vb) - (va < vb);
}

static uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

int main(void) {
    edge_device_state_t st;
    memset(&st, 0, sizeof(st));
    uint8_t buf[64];

    /* 1. Gain clamping 0..80 */
    uint8_t gain_hi = 120U;
    size_t flen = edge_encode_frame(EDGE_OP_PDM_GAIN_L, &gain_hi, 1U, buf, sizeof(buf));
    assert(flen == 6U);
    assert(edge_dispatch_frame(&st, buf, flen) == EDGE_OK);
    assert(st.pdm_gain_l == 80U);

    /* 2. CRC corruption must reject */
    buf[3] ^= 0x01U;
    assert(edge_dispatch_frame(&st, buf, flen) == EDGE_ERR_CRC);

    /* 3. Bare reset probe without "RST1" must fail closed */
    uint8_t empty_probe = 0U;
    flen = edge_encode_frame(EDGE_OP_GUARD_RESET, &empty_probe, 0U, buf, sizeof(buf));
    assert(edge_dispatch_frame(&st, buf, flen) == EDGE_ERR_GUARD_BLOCKED);
    assert(st.reset_count == 0U);

    uint8_t wrong_magic[4] = {'R', 'S', 'T', '0'};
    flen = edge_encode_frame(EDGE_OP_GUARD_RESET, wrong_magic, 4U, buf, sizeof(buf));
    assert(edge_dispatch_frame(&st, buf, flen) == EDGE_ERR_GUARD_BLOCKED);
    assert(st.reset_count == 0U);

    /* 4. Valid "RST1" magic executes guarded reset */
    uint8_t good_magic[4] = {'R', 'S', 'T', '1'};
    flen = edge_encode_frame(EDGE_OP_GUARD_RESET, good_magic, 4U, buf, sizeof(buf));
    assert(edge_dispatch_frame(&st, buf, flen) == EDGE_OK);
    assert(st.reset_count == 1U);
    assert(st.pdm_gain_l == 40U);

    /* 5. RGB LED pattern & range validation */
    uint8_t led_ok[5] = {29U, 78U, 216U, 3U, 25U};
    flen = edge_encode_frame(EDGE_OP_RGB_LED, led_ok, 5U, buf, sizeof(buf));
    assert(edge_dispatch_frame(&st, buf, flen) == EDGE_OK);
    assert(st.led_pattern == 3U && st.led_period_ds == 25U);

    uint8_t led_bad[5] = {29U, 78U, 216U, 9U, 25U};
    flen = edge_encode_frame(EDGE_OP_RGB_LED, led_bad, 5U, buf, sizeof(buf));
    assert(edge_dispatch_frame(&st, buf, flen) == EDGE_ERR_RANGE);

    /* 6. Microbenchmark: 100 batches of 1,000 frame decodes */
    uint8_t bench_frame[64];
    size_t blen = edge_encode_frame(EDGE_OP_RGB_LED, led_ok, 5U, bench_frame, sizeof(bench_frame));
    uint64_t samples[100];
    for (int b = 0; b < 100; ++b) {
        uint64_t t0 = now_ns();
        for (int k = 0; k < 1000; ++k) {
            edge_status_t s = edge_dispatch_frame(&st, bench_frame, blen);
            if (s != EDGE_OK) {
                return 2;
            }
        }
        samples[b] = now_ns() - t0;
    }
    qsort(samples, 100, sizeof(uint64_t), cmp_u64);
    double med_ns_per_frame = (double)samples[50] / 1000.0;
    double p95_ns_per_frame = (double)samples[95] / 1000.0;

    printf("{\"c11_tests_passed\":6,\"frames_benchmarked\":100000,\"median_ns_per_frame\":%.1f,\"p95_ns_per_frame\":%.1f}\n",
           med_ns_per_frame, p95_ns_per_frame);
    return 0;
}
