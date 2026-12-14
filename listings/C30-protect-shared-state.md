~~~rust
use sensor_ingest::{Decoder, inspect_frames};
use std::sync::{Arc, Mutex, OnceLock};
use std::thread;

#[derive(Default, Debug, PartialEq, Eq)]
struct Totals {
    frames: usize,
    bytes: usize,
}

fn main() {
    let limit = Arc::new(OnceLock::new());
    let totals = Arc::new(Mutex::new(Totals::default()));
    let observer = Arc::downgrade(&totals);

    assert_eq!(limit.set(8), Ok(()));
    assert_eq!(limit.set(9), Err(9));

    let workers: Vec<_> = [b"\x00\x06lab=-2".as_slice(), b"\x00\x05lab=3".as_slice()]
        .into_iter()
        .map(|input| {
            let limit = Arc::clone(&limit);
            let totals = Arc::clone(&totals);
            thread::spawn(move || {
                let mut decoder = Decoder::new(input, *limit.get().unwrap());
                let mut bytes = 0;
                let frames = inspect_frames(&mut decoder, |frame| bytes += frame.len())
                    .expect("valid fixture");

                let mut published = totals.lock().unwrap();
                let next = Totals {
                    frames: published.frames.checked_add(frames).unwrap(),
                    bytes: published.bytes.checked_add(bytes).unwrap(),
                };
                *published = next;
            })
        })
        .collect();

    for worker in workers {
        worker.join().expect("worker panicked");
    }

    assert_eq!(*observer.upgrade().unwrap().lock().unwrap(), Totals {
        frames: 2,
        bytes: 11,
    });
    drop(totals);
    assert!(observer.upgrade().is_none());
}
~~~

~~~rust
use std::sync::{Barrier, Mutex, TryLockError};
use std::thread;

fn main() {
    let totals = Mutex::new(0);
    let acquired = Barrier::new(2);
    let observed = Barrier::new(2);

    thread::scope(|scope| {
        scope.spawn(|| {
            let mut held = totals.lock().unwrap();
            *held += 1;
            acquired.wait();
            observed.wait();
            drop(held);
        });

        acquired.wait();
        let blocked = matches!(totals.try_lock(), Err(TryLockError::WouldBlock));
        observed.wait();
        assert!(blocked);
    });
    assert_eq!(*totals.lock().unwrap(), 1);
}
~~~

~~~rust
use std::sync::Mutex;
use std::thread;

#[derive(Debug, PartialEq, Eq)]
struct State {
    current: (usize, usize),
    rollback: Option<(usize, usize)>,
}

fn main() {
    let totals = Mutex::new(State {
        current: (1, 6),
        rollback: None,
    });

    let outcome = thread::scope(|scope| {
        scope.spawn(|| {
            let mut state = totals.lock().unwrap();
            state.rollback = Some(state.current);
            state.current.0 += 1;
            panic!("interrupted fixture update");
        }).join()
    });

    assert!(outcome.is_err());
    let mut state = totals.lock().unwrap_err().into_inner();
    assert_eq!(state.current, (2, 6));
    state.current = state.rollback.take().expect("rollback record");
    totals.clear_poison();
    drop(state);

    let restored = totals.lock().unwrap();
    assert_eq!(restored.current, (1, 6));
    assert_eq!(restored.rollback, None);
}
~~~
