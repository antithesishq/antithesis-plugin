use antithesis_instrumentation as _;
use antithesis_sdk::assert_reachable;
use serde_json::json;
use std::{thread, time::Duration};

fn step(i: u64) {
    match i % 3 {
        0 => {
            assert_reachable!("rust branch 0", &json!({}));
        }
        1 => {
            assert_reachable!("rust branch 1", &json!({}));
        }
        _ => {
            assert_reachable!("rust branch 2", &json!({}));
        }
    }
}

// Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps.
fn main() {
    antithesis_sdk::antithesis_init();
    assert_reachable!("rust started", &json!({}));
    let n: u64 = std::env::var("ITERATIONS").ok().and_then(|v| v.parse().ok()).unwrap_or(0);
    let mut i = 0;
    while n == 0 || i < n {
        step(i);
        thread::sleep(Duration::from_millis(50));
        i += 1;
    }
}
