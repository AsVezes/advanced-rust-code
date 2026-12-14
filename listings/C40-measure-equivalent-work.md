~~~rust
use std::{hint::black_box, time::{Duration, Instant}};

trait Score {
    fn score(&self, bytes: &[u8]) -> u64;
}

struct Sum;

impl Score for Sum {
    fn score(&self, bytes: &[u8]) -> u64 {
        bytes.iter().map(|&byte| u64::from(byte)).sum()
    }
}

fn trial(rounds: usize, mut measure: impl FnMut() -> u64) -> (Duration, u64) {
    let start = Instant::now();
    let mut checksum = 0_u64;
    for _ in 0..rounds {
        checksum = checksum.wrapping_add(black_box(measure()));
    }
    (start.elapsed(), checksum)
}

fn main() {
    let sum = Sum;
    let erased: &dyn Score = black_box(&sum);
    for size in [32, 1024, 8192] {
        let bytes = vec![7_u8; size];
        let expected = 1_000 * 7 * size as u64;
        let orders = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
        let borrowed = || sum.score(black_box(&bytes));
        let owned = || sum.score(black_box(&bytes).to_vec().as_slice());
        let dynamic = || erased.score(black_box(&bytes));
        let _ = trial(20, borrowed);
        let _ = trial(20, owned);
        let _ = trial(20, dynamic);
        for (sample, order) in orders.into_iter().enumerate() {
            for route in order {
                let (label, (elapsed, checksum)) = match route {
                    0 => ("borrowed", trial(1_000, borrowed)),
                    1 => ("owned", trial(1_000, owned)),
                    _ => ("dyn", trial(1_000, dynamic)),
                };
                assert_eq!(checksum, expected);
                println!("{size},{sample},{label},{},{checksum}", elapsed.as_nanos());
            }
        }
    }
}
~~~
