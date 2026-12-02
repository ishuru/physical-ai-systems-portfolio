use std::collections::BTreeMap;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum NodeKind {
    Local,
    Cloud,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AgentJob {
    pub id: String,
    pub priority: u8, // 0 = P0, 1 = P1, 2 = P2
    pub complexity: u8,
    pub contains_private_ip: bool,
    pub tokens_est: u64,
}

#[derive(Debug, Clone)]
pub struct NodeState {
    pub name: String,
    pub kind: NodeKind,
    pub temp_c: f32,
    pub temp_ceiling_c: f32,
    pub hysteresis_c: f32,
    pub throttled_until_cool: bool,
    pub tokens_remaining: u64,
    pub rpm_remaining: u32,
}

impl NodeState {
    pub fn update_thermal_gate(&mut self) {
        if self.temp_c >= self.temp_ceiling_c {
            self.throttled_until_cool = true;
        } else if self.throttled_until_cool
            && self.temp_c <= (self.temp_ceiling_c - self.hysteresis_c)
        {
            self.throttled_until_cool = false;
        }
    }

    pub fn can_admit(&mut self, job: &AgentJob) -> bool {
        self.update_thermal_gate();
        if self.throttled_until_cool {
            return false;
        }
        if self.tokens_remaining < job.tokens_est || self.rpm_remaining == 0 {
            return false;
        }
        true
    }
}

#[derive(Debug, Default)]
pub struct ScheduleResult {
    pub assignments: BTreeMap<String, Vec<String>>,
    pub deferred: Vec<String>,
    pub privacy_leaks: usize,
    pub thermal_breaches: usize,
}

pub fn schedule_jobs(jobs: &[AgentJob], nodes: &mut [NodeState]) -> ScheduleResult {
    let mut res = ScheduleResult::default();
    for n in nodes.iter() {
        res.assignments.insert(n.name.clone(), Vec::new());
    }

    let mut ordered: Vec<&AgentJob> = jobs.iter().collect();
    ordered.sort_by(|a, b| {
        a.priority
            .cmp(&b.priority)
            .then_with(|| b.complexity.cmp(&a.complexity))
            .then_with(|| a.id.cmp(&b.id))
    });

    for job in ordered {
        let prefer_local_only = job.contains_private_ip;
        let prefer_local_first = !prefer_local_only && job.complexity <= 2;

        let mut chosen_idx: Option<usize> = None;

        // Pass 1: preferred tier
        for (idx, node) in nodes.iter_mut().enumerate() {
            let match_tier = if prefer_local_only || prefer_local_first {
                node.kind == NodeKind::Local
            } else {
                node.kind == NodeKind::Cloud
            };
            if match_tier && node.can_admit(job) {
                chosen_idx = Some(idx);
                break;
            }
        }

        // Pass 2: fallback only allowed for non-private jobs
        if chosen_idx.is_none() && !prefer_local_only {
            for (idx, node) in nodes.iter_mut().enumerate() {
                if node.can_admit(job) {
                    chosen_idx = Some(idx);
                    break;
                }
            }
        }

        match chosen_idx {
            Some(idx) => {
                let node = &mut nodes[idx];
                if job.contains_private_ip && node.kind == NodeKind::Cloud {
                    res.privacy_leaks += 1;
                }
                if node.temp_c >= node.temp_ceiling_c {
                    res.thermal_breaches += 1;
                }
                node.tokens_remaining -= job.tokens_est;
                node.rpm_remaining -= 1;
                res.assignments
                    .get_mut(&node.name)
                    .expect("node initialized")
                    .push(job.id.clone());
            }
            None => res.deferred.push(job.id.clone()),
        }
    }

    res
}

#[cfg(test)]
mod tests {
    use super::*;

    fn mk_nodes(local_temp: f32, local_tokens: u64, cloud_tokens: u64) -> Vec<NodeState> {
        vec![
            NodeState {
                name: "local-edge".into(),
                kind: NodeKind::Local,
                temp_c: local_temp,
                temp_ceiling_c: 82.0,
                hysteresis_c: 5.0,
                throttled_until_cool: false,
                tokens_remaining: local_tokens,
                rpm_remaining: 10_000,
            },
            NodeState {
                name: "frontier-cloud".into(),
                kind: NodeKind::Cloud,
                temp_c: 42.0,
                temp_ceiling_c: 90.0,
                hysteresis_c: 5.0,
                throttled_until_cool: false,
                tokens_remaining: cloud_tokens,
                rpm_remaining: 10_000,
            },
        ]
    }

    #[test]
    fn private_ip_never_routes_to_cloud_even_when_local_overheated() {
        let jobs = vec![
            AgentJob {
                id: "priv-1".into(),
                priority: 0,
                complexity: 5,
                contains_private_ip: true,
                tokens_est: 200,
            },
            AgentJob {
                id: "pub-1".into(),
                priority: 1,
                complexity: 5,
                contains_private_ip: false,
                tokens_est: 200,
            },
        ];
        let mut nodes = mk_nodes(84.0, 50_000, 50_000);
        let res = schedule_jobs(&jobs, &mut nodes);
        assert_eq!(res.privacy_leaks, 0);
        assert_eq!(res.thermal_breaches, 0);
        assert_eq!(res.deferred, vec!["priv-1"]);
        assert_eq!(res.assignments["frontier-cloud"], vec!["pub-1"]);
    }

    #[test]
    fn thermal_hysteresis_prevents_flapping() {
        let mut node = NodeState {
            name: "local".into(),
            kind: NodeKind::Local,
            temp_c: 82.0,
            temp_ceiling_c: 82.0,
            hysteresis_c: 5.0,
            throttled_until_cool: false,
            tokens_remaining: 1000,
            rpm_remaining: 10,
        };
        let job = AgentJob {
            id: "j".into(),
            priority: 1,
            complexity: 1,
            contains_private_ip: false,
            tokens_est: 10,
        };
        assert!(!node.can_admit(&job));
        // Cools to 79C (above 82-5=77C) -> stays throttled
        node.temp_c = 79.0;
        assert!(!node.can_admit(&job));
        // Cools to 76.5C -> recovers cleanly
        node.temp_c = 76.5;
        assert!(node.can_admit(&job));
    }

    #[test]
    fn property_fuzz_500_workloads_zero_invariants_violated() {
        let mut seed: u64 = 0x5A88_0202_6120;
        let mut next_u64 = || {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
            seed
        };

        for round in 0..500 {
            let mut jobs = Vec::new();
            for j in 0..24 {
                let r = next_u64();
                jobs.push(AgentJob {
                    id: format!("r{round}-j{j}"),
                    priority: (r % 3) as u8,
                    complexity: ((r >> 4) % 5 + 1) as u8,
                    contains_private_ip: (r & 0x100) != 0,
                    tokens_est: ((r >> 10) % 400) + 50,
                });
            }
            let lt = 70.0 + ((next_u64() % 20) as f32);
            let mut nodes = mk_nodes(lt, 4_000, 8_000);
            let res = schedule_jobs(&jobs, &mut nodes);
            assert_eq!(res.privacy_leaks, 0);
            assert_eq!(res.thermal_breaches, 0);
            for n in &nodes {
                assert!(n.tokens_remaining <= 8_000);
            }
        }
    }
}
