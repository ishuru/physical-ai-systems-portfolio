use pacer_core::{schedule_jobs, AgentJob, NodeKind, NodeState};
use std::time::Instant;

fn main() {
    let total_jobs = 10_000;
    let mut jobs = Vec::with_capacity(total_jobs);
    for i in 0..total_jobs {
        jobs.push(AgentJob {
            id: format!("job-{i:05}"),
            priority: (i % 3) as u8,
            complexity: ((i % 5) + 1) as u8,
            contains_private_ip: i % 4 == 0,
            tokens_est: 120,
        });
    }

    let mut nodes = vec![
        NodeState {
            name: "local-edge".into(),
            kind: NodeKind::Local,
            temp_c: 64.0,
            temp_ceiling_c: 82.0,
            hysteresis_c: 5.0,
            throttled_until_cool: false,
            tokens_remaining: 5_000_000,
            rpm_remaining: 50_000,
        },
        NodeState {
            name: "frontier-cloud".into(),
            kind: NodeKind::Cloud,
            temp_c: 40.0,
            temp_ceiling_c: 90.0,
            hysteresis_c: 5.0,
            throttled_until_cool: false,
            tokens_remaining: 10_000_000,
            rpm_remaining: 50_000,
        },
    ];

    let mut run_us = Vec::with_capacity(20);
    let mut last_leaks = 0;
    let mut last_breaches = 0;
    let mut last_assigned = 0;

    for _ in 0..20 {
        let mut n_clone = nodes.clone();
        let t0 = Instant::now();
        let res = schedule_jobs(&jobs, &mut n_clone);
        run_us.push(t0.elapsed().as_micros() as u64);
        last_leaks = res.privacy_leaks;
        last_breaches = res.thermal_breaches;
        last_assigned = res.assignments.values().map(|v| v.len()).sum();
        nodes[0].temp_c = 64.0;
    }
    run_us.sort_unstable();
    let median_us = run_us[run_us.len() / 2];
    let p95_us = run_us[(run_us.len() * 95) / 100];
    let jobs_per_sec = ((total_jobs as f64) / ((median_us as f64) / 1_000_000.0)).round() as u64;

    println!(
        "{{\"jobs_per_batch\":{total_jobs},\"assigned\":{last_assigned},\"median_us\":{median_us},\"p95_us\":{p95_us},\"jobs_per_sec\":{jobs_per_sec},\"privacy_leaks\":{last_leaks},\"thermal_breaches\":{last_breaches}}}"
    );
}
