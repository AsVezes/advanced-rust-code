~~~{.rust .reader-file data-path="src/source.rs"}
use std::io::Read;

use crate::{Decoder, FrameError};

/// The frame may borrow from this source for the duration of the current step.
pub trait FrameSource {
    type Frame<'a>: AsRef<[u8]>
    where
        Self: 'a;

    fn next(&mut self) -> Result<Option<Self::Frame<'_>>, FrameError>;
}

impl<R: Read> FrameSource for Decoder<R> {
    type Frame<'a>
        = &'a [u8]
    where
        Self: 'a;

    fn next(&mut self) -> Result<Option<Self::Frame<'_>>, FrameError> {
        self.next_frame()
    }
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod source;
pub use source::FrameSource;
~~~

~~~rust
use sensor_ingest::{Decoder, FrameError, FrameSource};

fn first_len<S: FrameSource>(source: &mut S) -> Result<Option<usize>, FrameError> {
    Ok(source.next()?.map(|frame| frame.as_ref().len()))
}

fn main() {
    let mut decoder = Decoder::new(&b"\x00\x02ab\x00\x01z"[..], 8);
    assert_eq!(first_len(&mut decoder).unwrap(), Some(2));
    assert_eq!(first_len(&mut decoder).unwrap(), Some(1));
    assert_eq!(first_len(&mut decoder).unwrap(), None);
}
~~~

~~~rust,compile_fail,E0499
use sensor_ingest::{Decoder, FrameSource};

fn main() {
    let mut decoder = Decoder::new(&b"\x00\x01a\x00\x01b"[..], 8);
    let first = FrameSource::next(&mut decoder).unwrap().unwrap();
    let _later = FrameSource::next(&mut decoder).unwrap().unwrap();
    assert_eq!(first, b"a");
}
~~~

~~~rust
use sensor_ingest::{Decoder, FrameError, FrameSource};

struct Owned<S>(S);

impl<S: FrameSource> FrameSource for Owned<S> {
    type Frame<'a> = Vec<u8> where Self: 'a;

    fn next(&mut self) -> Result<Option<Self::Frame<'_>>, FrameError> {
        Ok(self.0.next()?.map(|view| view.as_ref().to_vec()))
    }
}

fn collect_lengths<S: FrameSource>(source: &mut S) -> Result<Vec<usize>, FrameError> {
    let mut lengths = Vec::new();
    while let Some(frame) = source.next()? {
        lengths.push(frame.as_ref().len());
    }
    Ok(lengths)
}

fn main() {
    let input = &b"\x00\x02ab\x00\x01z"[..];
    let mut borrowed = Decoder::new(input, 8);
    assert_eq!(collect_lengths(&mut borrowed).unwrap(), [2, 1]);

    let mut adapter = Owned(Decoder::new(input, 8));
    let first = adapter.next().unwrap().unwrap();
    let second = adapter.next().unwrap().unwrap();
    assert_eq!(first, b"ab");
    assert_eq!(second, b"z");
    assert!(adapter.next().unwrap().is_none());
}
~~~

~~~rust
trait Layout {
    type Block<T, const N: usize>;
    fn filled<T: Copy, const N: usize>(item: T) -> Self::Block<T, N>;
}

struct Inline;

impl Layout for Inline {
    type Block<T, const N: usize> = [T; N];

    fn filled<T: Copy, const N: usize>(item: T) -> Self::Block<T, N> {
        [item; N]
    }
}

fn main() {
    let bytes: <Inline as Layout>::Block<u8, 2> = Inline::filled(7);
    let words: <Inline as Layout>::Block<u16, 3> = Inline::filled(1024);
    assert_eq!(bytes, [7, 7]);
    assert_eq!(words, [1024, 1024, 1024]);
}
~~~
