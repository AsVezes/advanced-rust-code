~~~{.rust .reader-file data-path="src/inspect.rs"}
use std::io::Read;

use crate::{Decoder, FrameError};

/// Observe each frame without extending the lifetime of its borrow.
pub fn inspect_frames<R, F>(decoder: &mut Decoder<R>, mut observe: F) -> Result<usize, FrameError>
where
    R: Read,
    F: for<'frame> FnMut(&'frame [u8]),
{
    let mut count = 0;
    while let Some(frame) = decoder.next_frame()? {
        observe(frame);
        count += 1;
    }
    Ok(count)
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod inspect;
pub use inspect::inspect_frames;
~~~

~~~rust
use sensor_ingest::{Decoder, inspect_frames};

fn main() {
    let mut decoder = Decoder::new(&b"\x00\x02ab\x00\x01z"[..], 8);
    let mut lengths = Vec::new();
    assert_eq!(
        inspect_frames(&mut decoder, |frame| lengths.push(frame.len())).unwrap(),
        2
    );
    assert_eq!(lengths, [2, 1]);
}
~~~

~~~rust,compile_fail,E0521
use sensor_ingest::{Decoder, inspect_frames};

fn main() {
    let mut decoder = Decoder::new(&b"\x00\x01a"[..], 8);
    let mut saved = None;
    inspect_frames(&mut decoder, |frame| saved = Some(frame)).unwrap();
}
~~~

~~~rust
fn twice(mut f: impl FnMut(u8) -> bool) -> [bool; 2] {
    [f(1), f(5)]
}

fn once(f: impl FnOnce() -> String) -> String {
    f()
}

fn main() {
    let limit = 3;
    let threshold = move |byte| byte > limit;
    assert_eq!(twice(threshold), [false, true]);

    let mut seen = 0;
    assert_eq!(twice(|_| {
        seen += 1;
        seen == 2
    }), [false, true]);
    assert_eq!(seen, 2);

    let label = String::from("sensor");
    let consume = move || label;
    assert_eq!(once(consume), "sensor");

    let function: fn(&[u8]) -> usize = |frame| frame.len();
    assert_eq!(function(b"ab"), 2);
}
~~~

~~~rust
fn chosen<'a>(input: &'a [u8], mut observe: impl FnMut(&'a [u8])) {
    observe(input);
}

fn local_pair(input: &[u8], mut observe: impl for<'a> FnMut(&'a [u8])) {
    observe(input);
    {
        let scratch = [9_u8, 8];
        observe(&scratch);
    }
}

fn main() {
    let frame = [4_u8];
    let mut retained = None;
    chosen(&frame, |bytes| retained = Some(bytes));
    assert_eq!(retained.unwrap(), &[4]);

    let mut lengths = Vec::new();
    local_pair(&frame, |bytes| lengths.push(bytes.len()));
    assert_eq!(lengths, [1, 2]);
}
~~~

~~~rust
fn payload(bytes: &[u8]) -> &[u8] {
    &bytes[2..]
}

fn inspect(
    caller_frame: &[u8],
    project: impl for<'a> Fn(&'a [u8]) -> &'a [u8],
) -> (usize, usize) {
    let scratch = [0, 1, b'x'];
    (project(caller_frame).len(), project(&scratch).len())
}

fn main() {
    assert_eq!(inspect(b"\x00\x02ab", payload), (2, 1));
}
~~~
