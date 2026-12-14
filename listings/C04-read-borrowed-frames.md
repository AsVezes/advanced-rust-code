~~~{.rust .reader-file data-path="src/decoder.rs"}
use std::io::{self, Read};

use crate::{HeaderError, payload_length};

#[derive(Debug)]
pub enum FrameError {
    InvalidLength(HeaderError),
    Truncated { expected: usize, received: usize },
    Io(io::Error),
}

pub struct Decoder<R> {
    input: R,
    buffer: Vec<u8>,
    limit: usize,
    terminal: bool,
}
~~~

~~~{.rust .reader-file data-path="src/decoder.rs"}
impl<R: Read> Decoder<R> {
    pub fn new(input: R, limit: usize) -> Self {
        Self {
            input,
            buffer: Vec::new(),
            limit,
            terminal: false,
        }
    }

    /// Return a view valid until the decoder is used again.
    ///
    /// EOF or the first error ends this decoder. A failed decoder cannot
    /// identify another frame boundary.
    pub fn next_frame(&mut self) -> Result<Option<&[u8]>, FrameError> {
        if self.terminal {
            return Ok(None);
        }
        self.terminal = true;
        let mut header = [0; 2];
        let received = fill(&mut self.input, &mut header)?;
        if received == 0 {
            return Ok(None);
        }
        expect_count(2, received)?;
        let length = payload_length(header, self.limit).map_err(FrameError::InvalidLength)?;
        self.buffer.resize(length, 0);
        let received = fill(&mut self.input, &mut self.buffer)?;
        expect_count(length, received)?;
        self.terminal = false;
        Ok(Some(&self.buffer))
    }
}
~~~

~~~{.rust .reader-file data-path="src/decoder.rs"}
fn fill(mut source: impl Read, output: &mut [u8]) -> Result<usize, FrameError> {
    let mut count = 0;
    while count < output.len() {
        match source.read(&mut output[count..]) {
            Ok(0) => break,
            Ok(read) => count += read,
            Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(FrameError::Io(error)),
        }
    }
    Ok(count)
}

fn expect_count(expected: usize, received: usize) -> Result<(), FrameError> {
    if expected == received {
        Ok(())
    } else {
        Err(FrameError::Truncated { expected, received })
    }
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod decoder;

pub use decoder::{Decoder, FrameError};
~~~

~~~rust
use sensor_ingest::Decoder;
use std::io::{self, Read};

struct Fragmented<'a> {
    bytes: &'a [u8],
    calls: usize,
}

impl Read for Fragmented<'_> {
    fn read(&mut self, output: &mut [u8]) -> io::Result<usize> {
        if output.is_empty() {
            return Ok(0);
        }
        self.calls += 1;
        if self.calls == 2 {
            return Err(io::ErrorKind::Interrupted.into());
        }
        self.bytes.read(&mut output[..1])
    }
}

fn main() {
    let source = Fragmented { bytes: b"\x00\x01\xff", calls: 0 };
    let mut decoder = Decoder::new(source, 1);
    let frame = decoder.next_frame().unwrap().unwrap();
    assert_eq!(frame, [0xff]);
    assert_eq!(std::str::from_utf8(frame).unwrap_err().valid_up_to(), 0);
    assert_eq!(decoder.next_frame().unwrap(), None);
}
~~~

~~~rust,compile_fail,E0499
use sensor_ingest::Decoder;

fn main() {
    let mut decoder = Decoder::new(&b"\x00\x01a\x00\x01b"[..], 8);
    let first = decoder.next_frame().unwrap().unwrap();
    let _second = decoder.next_frame().unwrap().unwrap();
    assert_eq!(first, b"a");
}
~~~

~~~rust
use sensor_ingest::Decoder;

fn main() {
    let mut decoder = Decoder::new(&b"\x00\x01a\x00\x01b"[..], 8);
    let first = decoder.next_frame().unwrap().unwrap().to_vec();
    let second = decoder.next_frame().unwrap().unwrap();
    assert_eq!(first, b"a");
    assert_eq!(second, b"b");
}
~~~

~~~rust
use std::borrow::Cow;

fn normalize(input: &[u8]) -> Cow<'_, [u8]> {
    let mut result = Cow::Borrowed(input);
    if input.contains(&b'\r') {
        for byte in result.to_mut() {
            if *byte == b'\r' {
                *byte = b'\n';
            }
        }
    }
    result
}

fn main() {
    assert!(matches!(normalize(b"abc"), Cow::Borrowed(_)));
    let changed = normalize(b"a\rb");
    assert!(matches!(changed, Cow::Owned(_)));
    assert_eq!(&*changed, b"a\nb");
}
~~~
