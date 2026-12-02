# 04-edge-ble-tailnet-bridge

Clean-room embedded C11 BLE frame dispatcher (`CRC-16/CCITT`, clamped PDM gain, `"RST1"`-guarded reset) paired with a fail-closed Tailscale-identity Durable Object routing reference.

## Build & Run
```bash
mkdir -p build
clang -std=c11 -Wall -Wextra -Werror -O2 firmware/src/edge_protocol.c firmware/tests/test_edge_protocol.c -o build/test_edge_protocol
./build/test_edge_protocol
node edge-bridge/test_tailnet_router.mjs
```
