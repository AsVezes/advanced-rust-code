~~~rust
use sensor_ingest::{Decoder, FrameError, inspect_frames};
use std::thread;

#[derive(Debug, PartialEq, Eq)]
struct Batch {
    frames: usize,
    payload_bytes: usize,
}

fn summarize(input: &[u8]) -> Result<Batch, FrameError> {
    let mut decoder = Decoder::new(input, 8);
    let mut payload_bytes = 0;
    let frames = inspect_frames(&mut decoder, |frame| {
        payload_bytes += frame.len();
    })?;
    Ok(Batch { frames, payload_bytes })
}

fn main() {
    let bytes = b"\x00\x06lab=-2\x00\x06roof=7\x00\x05lab=3".to_vec();
    let (first, second) = bytes.split_at(8);

    let (left, right) = thread::scope(|scope| {
        let left = scope.spawn(move || summarize(first));
        let right = scope.spawn(move || summarize(second));
        (left.join(), right.join())
    });

    assert_eq!(left.expect("first worker panicked").unwrap(),
        Batch { frames: 1, payload_bytes: 6 });
    assert_eq!(right.expect("second worker panicked").unwrap(),
        Batch { frames: 2, payload_bytes: 11 });
}
~~~

~~~rust
use sensor_ingest::{Decoder, FrameError, inspect_frames};
use std::thread;

fn start(batch: Vec<u8>) -> thread::JoinHandle<Result<usize, FrameError>> {
    thread::spawn(move || {
        let mut decoder = Decoder::new(batch.as_slice(), 8);
        inspect_frames(&mut decoder, |_| {})
    })
}

fn main() {
    let handle = start(b"\x00\x06lab=-2".to_vec());
    assert_eq!(handle.join().expect("worker panicked").unwrap(), 1);
}
~~~

~~~rust,compile_fail,E0597
use std::thread;

fn main() {
    let bytes = vec![1_u8, 2];
    let view = bytes.as_slice();
    let handle = thread::spawn(move || view.len());
    assert_eq!(handle.join().unwrap(), 2);
}
~~~

~~~rust,compile_fail,E0277
use std::{rc::Rc, thread};

fn main() {
    let bytes = Rc::new(vec![1_u8, 2]);
    let handle = thread::spawn(move || bytes.len());
    assert_eq!(handle.join().unwrap(), 2);
}
~~~
