use s1d_loopback::{start_loopback_server, WarmLocalMockEngine};
use std::time::Duration;

fn main() {
    let handle = start_loopback_server(
        "127.0.0.1:0",
        WarmLocalMockEngine {
            model: "litert-system1-2b".into(),
        },
    )
    .expect("start loopback");
    println!("s1d-loopback listening on http://{}", handle.addr);
    std::thread::sleep(Duration::from_millis(50));
    handle.shutdown();
}
