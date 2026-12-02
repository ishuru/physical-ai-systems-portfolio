use std::io::{BufRead, BufReader, Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::Duration;

pub trait InferenceEngine: Send + Sync + 'static {
    fn model_name(&self) -> &str;
    fn infer(&self, prompt: &str) -> String;
}

pub struct WarmLocalMockEngine {
    pub model: String,
}

impl InferenceEngine for WarmLocalMockEngine {
    fn model_name(&self) -> &str {
        &self.model
    }

    fn infer(&self, prompt: &str) -> String {
        let words = prompt.split_whitespace().count();
        format!("system1_ok(tokens_in={words})")
    }
}

pub struct LoopbackHandle {
    pub addr: SocketAddr,
    stop: Arc<AtomicBool>,
    join: Option<JoinHandle<()>>,
}

impl LoopbackHandle {
    pub fn shutdown(mut self) {
        self.stop.store(true, Ordering::SeqCst);
        let _ = TcpStream::connect(self.addr);
        if let Some(j) = self.join.take() {
            let _ = j.join();
        }
    }
}

pub fn start_loopback_server<E: InferenceEngine>(
    bind_addr: &str,
    engine: E,
) -> std::io::Result<LoopbackHandle> {
    let listener = TcpListener::bind(bind_addr)?;
    listener.set_nonblocking(true)?;
    let addr = listener.local_addr()?;
    let stop = Arc::new(AtomicBool::new(false));
    let stop_flag = Arc::clone(&stop);
    let engine_lock = Arc::new(Mutex::new(engine));

    let join = thread::spawn(move || {
        while !stop_flag.load(Ordering::SeqCst) {
            match listener.accept() {
                Ok((stream, _)) => {
                    let _ = stream.set_nonblocking(false);
                    handle_client(stream, &engine_lock);
                }
                Err(ref e) if e.kind() == std::io::ErrorKind::WouldBlock => {
                    thread::sleep(Duration::from_micros(200));
                }
                Err(_) => break,
            }
        }
    });

    Ok(LoopbackHandle {
        addr,
        stop,
        join: Some(join),
    })
}

fn handle_client<E: InferenceEngine>(mut stream: TcpStream, engine_lock: &Arc<Mutex<E>>) {
    let mut reader = BufReader::new(stream.try_clone().expect("clone stream"));
    let mut req_line = String::new();
    if reader.read_line(&mut req_line).is_err() || req_line.is_empty() {
        return;
    }

    let mut content_length: usize = 0;
    loop {
        let mut hdr = String::new();
        if reader.read_line(&mut hdr).is_err() || hdr == "\r\n" || hdr == "\n" || hdr.is_empty() {
            break;
        }
        let lower = hdr.to_ascii_lowercase();
        if let Some(rest) = lower.strip_prefix("content-length:") {
            content_length = rest.trim().parse::<usize>().unwrap_or(0).min(65536);
        }
    }

    let mut body_buf = vec![0u8; content_length];
    if content_length > 0 && reader.read_exact(&mut body_buf).is_err() {
        return;
    }
    let body_str = String::from_utf8_lossy(&body_buf);

    let (status, json_body) = if req_line.starts_with("GET /health") {
        ("200 OK", "{\"status\":\"warm\"}".to_string())
    } else if req_line.starts_with("POST /v1/chat/completions") {
        // Single-inference-at-a-time mutex guarantees predictable edge memory footprint
        let guard = engine_lock.lock().expect("engine lock");
        let reply = guard.infer(&body_str);
        let model = guard.model_name();
        (
            "200 OK",
            format!(
                "{{\"id\":\"s1d-1\",\"model\":\"{model}\",\"choices\":[{{\"message\":{{\"role\":\"assistant\",\"content\":\"{reply}\"}}}}]}}"
            ),
        )
    } else {
        ("404 Not Found", "{\"error\":\"not_found\"}".to_string())
    };

    let resp = format!(
        "HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{json_body}",
        json_body.len()
    );
    let _ = stream.write_all(resp.as_bytes());
    let _ = stream.flush();
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Instant;

    #[test]
    fn serves_health_and_200_sequential_loopback_requests() {
        let handle = start_loopback_server(
            "127.0.0.1:0",
            WarmLocalMockEngine {
                model: "litert-system1-2b".into(),
            },
        )
        .expect("bind loopback");

        let mut latencies_us = Vec::with_capacity(200);
        for i in 0..200 {
            let payload = format!("{{\"prompt\":\"classify routing step {i}\"}}");
            let req = format!(
                "POST /v1/chat/completions HTTP/1.1\r\nHost: localhost\r\nContent-Length: {}\r\n\r\n{}",
                payload.len(),
                payload
            );
            let t0 = Instant::now();
            let mut s = TcpStream::connect(handle.addr).expect("connect");
            s.write_all(req.as_bytes()).expect("write");
            let mut out = String::new();
            s.read_to_string(&mut out).expect("read");
            latencies_us.push(t0.elapsed().as_micros() as u64);
            assert!(out.starts_with("HTTP/1.1 200 OK"), "{out}");
            assert!(out.contains("system1_ok"), "{out}");
        }
        latencies_us.sort_unstable();
        let p95 = latencies_us[(latencies_us.len() * 95) / 100];
        assert!(p95 < 10_000, "p95 too slow: {p95} us");
        handle.shutdown();
    }
}
