~~~rust
use std::{sync::atomic::{AtomicUsize, Ordering::Relaxed}, thread};

fn main() {
    let completed = AtomicUsize::new(0);
    thread::scope(|scope| {
        for _ in 0..2 {
            let counter = &completed;
            scope.spawn(move || {
                for _ in 0..100 {
                    counter.fetch_add(1, Relaxed);
                }
            });
        }
    });
    assert_eq!(completed.load(Relaxed), 200);
}
~~~

~~~rust
use std::{sync::atomic::{AtomicBool, AtomicUsize, Ordering::*}, thread};

fn main() {
    let ready = AtomicBool::new(false);
    let reading = AtomicUsize::new(0);
    thread::scope(|scope| {
        scope.spawn(|| {
            reading.store(27, Relaxed);
            ready.store(true, Release);
        });

        // This is a single sample, not a spin loop.
        if ready.load(Acquire) {
            assert_eq!(reading.load(Relaxed), 27);
        }
    });
}
~~~

~~~rust
fn outcomes(synchronizes: bool) -> Vec<(bool, usize)> {
    let mut allowed = Vec::new();
    for flag in [false, true] {
        for data in [0, 27] {
            if !(synchronizes && flag && data == 0) {
                allowed.push((flag, data));
            }
        }
    }
    allowed
}

fn main() {
    assert!(outcomes(false).contains(&(true, 0)));
    assert!(!outcomes(true).contains(&(true, 0)));
    assert!(outcomes(true).contains(&(true, 27)));
}
~~~

~~~rust
fn visit(order: &mut Vec<usize>, explored: &mut usize, outcomes: &mut [[bool; 2]; 2]) {
    if order.len() == 4 {
        let mut stored = [false; 2];
        let mut observed = [false; 2];
        for &action in order.iter() {
            match action {
                0 => stored[0] = true,
                1 => observed[0] = stored[1],
                2 => stored[1] = true,
                3 => observed[1] = stored[0],
                _ => unreachable!(),
            }
        }
        outcomes[usize::from(observed[0])][usize::from(observed[1])] = true;
        *explored += 1;
        return;
    }

    for action in 0..4 {
        if order.contains(&action) || (action % 2 == 1 && !order.contains(&(action - 1))) {
            continue;
        }
        order.push(action);
        visit(order, explored, outcomes);
        order.pop();
    }
}

fn main() {
    let mut explored = 0;
    let mut outcomes = [[false; 2]; 2];
    visit(&mut Vec::new(), &mut explored, &mut outcomes);
    assert_eq!(explored, 6);
    assert_eq!(outcomes, [[false, true], [true, true]]);
}
~~~
