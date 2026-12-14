~~~{.rust .reader-file data-path="src/concurrent.rs"}
//! Ordered ingestion with a bounded handoff between one producer and one sink.

use std::{
    fmt,
    io::{self, Read},
    sync::mpsc::sync_channel,
    thread,
};

use crate::{Decoder, IngestError, Reading, ReadingError, Sink, Transform};

const MAX_QUEUE_CAPACITY: usize = 1024;

#[derive(Debug)]
#[non_exhaustive]
pub enum ConcurrentError {
    Ingest(IngestError),
    ProducerPanicked,
    InvalidCapacity { requested: usize, limit: usize },
    StartProducer(io::Error),
}
~~~

~~~{.rust .reader-file data-path="src/concurrent.rs"}
impl fmt::Display for ConcurrentError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Ingest(error) => error.fmt(output),
            Self::ProducerPanicked => output.write_str("ingestion producer panicked"),
            Self::InvalidCapacity { requested, limit } => {
                write!(output, "queue capacity {requested} exceeds limit {limit}")
            }
            Self::StartProducer(error) => {
                write!(output, "could not start ingestion producer: {error}")
            }
        }
    }
}

impl std::error::Error for ConcurrentError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Ingest(error) => Some(error),
            Self::StartProducer(error) => Some(error),
            Self::ProducerPanicked | Self::InvalidCapacity { .. } => None,
        }
    }
}

impl From<IngestError> for ConcurrentError {
    fn from(error: IngestError) -> Self {
        Self::Ingest(error)
    }
}
~~~

~~~{.rust .reader-file data-path="src/concurrent.rs"}
/// Deliver in input order. Zero queue capacity uses a rendezvous.
///
/// Capacity is capped at 1024 queue slots in this teaching configuration.
/// An out-of-range value returns an error before reading or spawning.
///
/// A framing or record error ends production and lets the sink drain prior
/// records. A sink error takes precedence, discards queued records, and can
/// leave the source ahead of the last successful delivery. Closing the queue
/// wakes a blocked sender but cannot interrupt an in-progress blocking read.
pub fn ingest_concurrent<R, T, S>(
    decoder: &mut Decoder<R>,
    policy: &mut T,
    destination: &mut S,
    capacity: usize,
) -> Result<usize, ConcurrentError>
where
    R: Read + Send,
    T: Transform<Record = Reading, Error = ReadingError> + Send,
    S: Sink + ?Sized,
{
    if capacity > MAX_QUEUE_CAPACITY {
        return Err(ConcurrentError::InvalidCapacity {
            requested: capacity,
            limit: MAX_QUEUE_CAPACITY,
        });
    }
    let (sender, receiver) = sync_channel(capacity);
    thread::scope(|scope| {
        let producer = thread::Builder::new()
            .spawn_scoped(scope, move || -> Result<(), IngestError> {
                while let Some(frame) = decoder.next_frame().map_err(IngestError::Framing)? {
                    let reading = policy.transform(frame).map_err(IngestError::Record)?;
                    if sender.send(reading).is_err() {
                        break;
                    }
                }
                Ok(())
            })
            .map_err(ConcurrentError::StartProducer)?;
~~~

~~~{.rust .reader-file data-path="src/concurrent.rs"}

        let received = receiver.into_iter().try_fold(0, |delivered, reading| {
            destination
                .record(&reading)
                .map_err(IngestError::Destination)?;
            Ok::<_, IngestError>(delivered + 1)
        });
        // The owning iterator has dropped the receiver before we join.
        let produced = producer.join();
        let delivered = received?;
        produced.map_err(|_| ConcurrentError::ProducerPanicked)??;
        Ok(delivered)
    })
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod concurrent;
pub use concurrent::{ConcurrentError, ingest_concurrent};
~~~

~~~rust
use sensor_ingest::{Decoder, Destination, Temperature, ingest, ingest_concurrent};

fn main() {
    let input = &b"\x00\x05lab=2\x00\x05lab=5\x00\x05lab=7"[..];
    let mut reference = Destination::new(Vec::new());
    let mut queued = Destination::new(Vec::new());
    assert_eq!(ingest(&mut Decoder::new(input, 8), &mut Temperature, &mut reference).unwrap(), 3);
    assert_eq!(ingest_concurrent(&mut Decoder::new(input, 8), &mut Temperature, &mut queued, 1).unwrap(), 3);
    let expected = reference.finish().unwrap();
    assert_eq!(expected, b"lab=2\nlab=5\nlab=7\n");
    assert_eq!(queued.finish().unwrap(), expected);
}
~~~
