~~~{.toml .reader-file data-path="Cargo.toml"}
[package]
name = "sensor-ingest"
version = "0.1.0"
edition = "2024"
publish = false

[features]
default = ["reporting"]
reporting = []
async-io = ["dep:tokio"]
derive = ["dep:sensor-ingest-macros"]

[dependencies]
tokio = { version = "=1.51.6", features = ["io-util", "rt"], optional = true }
sensor-ingest-macros = { path = "macros", optional = true }

[workspace]
members = ["macros"]
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
#[cfg(feature = "async-io")]
mod async_decoder;

#[cfg(feature = "async-io")]
pub use async_decoder::AsyncDecoder;
~~~

~~~{.rust .reader-file data-path="src/async_decoder.rs"}
//! Incremental async framing with progress stored in the decoder.

use std::io;
use tokio::io::{AsyncRead, AsyncReadExt};

use crate::{FrameError, payload_length};

pub struct AsyncDecoder<R> {
    input: R,
    limit: usize,
    header: [u8; 2],
    header_read: usize,
    buffer: Vec<u8>,
    payload_read: usize,
    reading_payload: bool,
    terminal: bool,
}

impl<R: AsyncRead + Unpin> AsyncDecoder<R> {
    pub fn new(input: R, limit: usize) -> Self {
        Self {
            input,
            limit,
            header: [0; 2],
            header_read: 0,
            buffer: Vec::new(),
            payload_read: 0,
            reading_payload: false,
            terminal: false,
        }
    }

    /// Read one frame. Dropping a pending call retains framing progress.
    ///
    /// The reader uses a cancel-safe single read at each suspension. Clean EOF
    /// or the first framing or I/O error makes the decoder terminal.
    pub async fn next_frame(&mut self) -> Result<Option<&[u8]>, FrameError> {
        if self.terminal {
            return Ok(None);
        }
        match self.read_frame().await {
            Ok(true) => Ok(Some(&self.buffer)),
            Ok(false) => {
                self.terminal = true;
                Ok(None)
            }
            Err(error) => {
                self.terminal = true;
                Err(error)
            }
        }
    }
~~~

~~~{.rust .reader-file data-path="src/async_decoder.rs"}
    async fn read_frame(&mut self) -> Result<bool, FrameError> {
        if !self.reading_payload {
            fill(&mut self.input, &mut self.header, &mut self.header_read).await?;
            if self.header_read == 0 {
                return Ok(false);
            }
            require_full(2, self.header_read)?;

            let length =
                payload_length(self.header, self.limit).map_err(FrameError::InvalidLength)?;
            self.buffer.resize(length, 0);
            self.reading_payload = true;
        }
        fill(&mut self.input, &mut self.buffer, &mut self.payload_read).await?;
        require_full(self.buffer.len(), self.payload_read)?;
        self.header_read = 0;
        self.payload_read = 0;
        self.reading_payload = false;
        Ok(true)
    }
}
~~~

~~~{.rust .reader-file data-path="src/async_decoder.rs"}
async fn fill(
    input: &mut (impl AsyncRead + Unpin),
    bytes: &mut [u8],
    received: &mut usize,
) -> Result<(), FrameError> {
    while *received < bytes.len() {
        match input.read(&mut bytes[*received..]).await {
            Ok(0) => break,
            Ok(count) => *received += count,
            Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(FrameError::Io(error)),
        }
    }
    Ok(())
}

fn require_full(expected: usize, received: usize) -> Result<(), FrameError> {
    if expected == received {
        Ok(())
    } else {
        Err(FrameError::Truncated { expected, received })
    }
}
~~~

~~~{.rust .reader-file data-path="tests/empty_header.rs"}
use sensor_ingest::{AsyncDecoder, Decoder, FrameError, HeaderError};

#[test]
fn empty_header_is_a_terminal_error() {
    let input = &b"\x00\x00\x00\x01a"[..];
    let mut sync = Decoder::new(input, 8);
    assert!(matches!(
        sync.next_frame(),
        Err(FrameError::InvalidLength(HeaderError::Empty))
    ));
    assert_eq!(sync.next_frame().unwrap(), None);

    let runtime = tokio::runtime::Builder::new_current_thread()
        .build()
        .unwrap();
    runtime.block_on(async {
        let mut asynchronous = AsyncDecoder::new(input, 8);
        assert!(matches!(
            asynchronous.next_frame().await,
            Err(FrameError::InvalidLength(HeaderError::Empty))
        ));
        assert_eq!(asynchronous.next_frame().await.unwrap(), None);
    });
}
~~~

~~~rust,compile_fail,E0499
use sensor_ingest::AsyncDecoder;

async fn retains_two_frames() {
    let mut decoder = AsyncDecoder::new(&b"\x00\x01a\x00\x01b"[..], 8);
    let first = decoder.next_frame().await.unwrap().unwrap();
    let _second = decoder.next_frame().await.unwrap().unwrap();
    assert_eq!(first, b"a");
}

fn main() {}
~~~
