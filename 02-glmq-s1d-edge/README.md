# 02-glmq-s1d-edge

Zero-dependency Rust `std` workspace pairing:
- `pacer-core`: Heterogeneous multi-agent router enforcing private-IP local fencing (`0` cloud leaks), thermal hysteresis backpressure, and sliding token/RPM quotas.
- `s1d-loopback`: Minimal single-inference-at-a-time loopback HTTP daemon serving OpenAI-compatible JSON completions.

## Run Tests & Benchmark
```bash
cargo test --release
cargo run --release --bin bench_pacer
```
