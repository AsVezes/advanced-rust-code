~~~{.rust .reader-append data-path="src/frame.rs"}
impl std::fmt::Display for HeaderError {
    fn fmt(&self, output: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Empty => write!(output, "empty frame"),
            Self::TooLarge { declared, limit } => {
                write!(output, "declared length {declared} exceeds limit {limit}")
            }
        }
    }
}

impl std::error::Error for HeaderError {}
~~~

~~~{.rust .reader-append data-path="src/decoder.rs"}
impl std::fmt::Display for FrameError {
    fn fmt(&self, output: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::InvalidLength(error) => error.fmt(output),
            Self::Truncated { expected, received } => {
                write!(
                    output,
                    "incomplete frame: expected {expected} bytes, received {received}"
                )
            }
            Self::Io(error) => error.fmt(output),
        }
    }
}

impl std::error::Error for FrameError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::InvalidLength(error) => Some(error),
            Self::Io(error) => Some(error),
            Self::Truncated { .. } => None,
        }
    }
}
~~~

~~~{.rust .reader-append data-path="src/transform.rs"}
impl std::fmt::Display for ReadingError {
    fn fmt(&self, output: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Utf8(_) => write!(output, "payload is not UTF-8"),
            Self::MissingSeparator => write!(output, "payload is missing the separator"),
            Self::EmptySensor => write!(output, "sensor name is empty"),
            Self::InvalidValue(_) => write!(output, "reading is not a signed 32-bit integer"),
        }
    }
}

impl std::error::Error for ReadingError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Utf8(error) => Some(error),
            Self::InvalidValue(error) => Some(error),
            _ => None,
        }
    }
}
~~~

~~~{.rust .reader-file data-path="src/ingest.rs"}
use std::{fmt, io, io::Read};

use crate::{Decoder, FrameError, Reading, ReadingError, Sink, Transform};

#[derive(Debug)]
#[non_exhaustive]
pub enum IngestError {
    Framing(FrameError),
    Record(ReadingError),
    Destination(io::Error),
}

impl fmt::Display for IngestError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        let stage = match self {
            Self::Framing(_) => "framing",
            Self::Record(_) => "record validation",
            Self::Destination(_) => "destination",
        };
        write!(output, "ingestion stopped during {stage}")
    }
}

impl std::error::Error for IngestError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(match self {
            Self::Framing(error) => error,
            Self::Record(error) => error,
            Self::Destination(error) => error,
        })
    }
}
~~~

~~~{.rust .reader-file data-path="src/ingest.rs"}
/// Deliver until EOF or the first error. Earlier deliveries are retained.
pub fn ingest<R, T, S>(
    decoder: &mut Decoder<R>,
    policy: &mut T,
    destination: &mut S,
) -> Result<usize, IngestError>
where
    R: Read,
    T: Transform<Record = Reading, Error = ReadingError>,
    S: Sink + ?Sized,
{
    let mut delivered = 0;
    while let Some(frame) = decoder.next_frame().map_err(IngestError::Framing)? {
        let record = policy.transform(frame).map_err(IngestError::Record)?;
        destination
            .record(&record)
            .map_err(IngestError::Destination)?;
        delivered += 1;
    }
    Ok(delivered)
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod ingest;
pub use ingest::{IngestError, ingest};
~~~

~~~rust
use sensor_ingest::{Decoder, Destination, IngestError, ReadingError, Temperature, encode_frame, ingest};
use std::error::Error;

fn main() {
    let mut input = encode_frame(b"lab=2", 8).unwrap();
    input.extend(encode_frame(b"broken", 8).unwrap());
    let mut decoder = Decoder::new(input.as_slice(), 8);
    let mut destination = Destination::new(Vec::new());
    let error = ingest(&mut decoder, &mut Temperature, &mut destination).unwrap_err();
    assert!(matches!(error, IngestError::Record(ReadingError::MissingSeparator)));
    assert!(error.source().is_some());
    assert_eq!(destination.finish().unwrap(), b"lab=2\n");
}
~~~

~~~rust
use sensor_ingest::{Decoder, IngestError, Reading, Sink, Temperature, ingest};
use std::{error::Error, io};

struct Attempts(Vec<i32>);

impl Sink for Attempts {
    fn record(&mut self, reading: &Reading) -> io::Result<()> {
        self.0.push(reading.value);
        if self.0.len() == 2 {
            return Err(io::Error::other("fixture failed after recording attempt"));
        }
        Ok(())
    }
}

fn main() {
    let input = &b"\x00\x05lab=2\x00\x05lab=5\x00\x05lab=7"[..];
    let mut decoder = Decoder::new(input, 8);
    let mut attempts = Attempts(Vec::new());
    let failure = ingest(&mut decoder, &mut Temperature, &mut attempts).unwrap_err();
    assert!(matches!(failure, IngestError::Destination(_)));
    let cause = failure.source().unwrap().downcast_ref::<io::Error>().unwrap();
    assert_eq!(cause.kind(), io::ErrorKind::Other);
    assert_eq!(attempts.0, [2, 5]);
    assert_eq!(decoder.next_frame().unwrap(), Some(&b"lab=7"[..]));
}
~~~

~~~rust
use sensor_ingest::{Decoder, FrameError, ReadingError, Temperature, Transform};

#[derive(Debug, Default)]
struct Report {
    accepted: Vec<(usize, i32)>,
    rejected: Vec<(usize, ReadingError)>,
}

fn collect(bytes: &[u8]) -> Result<Report, FrameError> {
    let mut decoder = Decoder::new(bytes, 8);
    let mut policy = Temperature;
    let mut report = Report::default();
    let mut ordinal = 0;
    while let Some(frame) = decoder.next_frame()? {
        ordinal += 1;
        match policy.transform(frame) {
            Ok(reading) => report.accepted.push((ordinal, reading.value)),
            Err(error) => report.rejected.push((ordinal, error)),
        }
    }
    Ok(report)
}

fn main() {
    let report = collect(b"\x00\x05lab=2\x00\x03bad\x00\x05lab=5").unwrap();
    assert_eq!(report.accepted, [(1, 2), (3, 5)]);
    assert!(matches!(report.rejected.as_slice(), [(2, ReadingError::MissingSeparator)]));
    assert!(matches!(collect(b"\x00\x05lab=2\x00"), Err(FrameError::Truncated { received: 1, .. })));
}
~~~
