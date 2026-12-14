~~~rust
use std::{future::Future, pin::pin, rc::Rc, task::{Context, Poll, Waker}};

trait LocalSink {
    async fn record(&mut self, value: usize);
}

struct Local(Rc<std::cell::Cell<usize>>);

impl LocalSink for Local {
    async fn record(&mut self, value: usize) {
        self.0.set(value);
    }
}

fn main() {
    let observed = Rc::new(std::cell::Cell::new(0));
    let mut sink = Local(Rc::clone(&observed));
    let mut work = pin!(sink.record(5));
    assert_eq!(work.as_mut().poll(&mut Context::from_waker(Waker::noop())), Poll::Ready(()));
    assert_eq!(observed.get(), 5);
}
~~~

~~~rust
use std::{future::Future, ops::AsyncFnMut, pin::pin, task::{Context, Poll, Waker}};

async fn replay(mut observe: impl AsyncFnMut(u8)) {
    observe(3).await;
    observe(7).await;
}

fn main() {
    let mut observed = Vec::new();
    {
        let mut work = pin!(replay(async |value| observed.push(value)));
        assert_eq!(work.as_mut().poll(&mut Context::from_waker(Waker::noop())), Poll::Ready(()));
    }
    assert_eq!(observed, [3, 7]);
}
~~~

~~~{.rust .reader-file data-path="src/async_ingest.rs"}
use std::{future::Future, io, pin::Pin};
use tokio::io::{AsyncRead, AsyncWrite, AsyncWriteExt};

use crate::{AsyncDecoder, IngestError, Reading, ReadingError, Transform};

/// Destination whose delivery futures can move between runtime threads.
pub trait AsyncSink: Send {
    fn record<'a>(
        &'a mut self,
        reading: &'a Reading,
    ) -> impl Future<Output = io::Result<()>> + Send + 'a;
}

/// Erased destination. Each call allocates a boxed future through the adapter.
pub trait DynAsyncSink: Send {
    fn record_boxed<'a>(
        &'a mut self,
        reading: &'a Reading,
    ) -> Pin<Box<dyn Future<Output = io::Result<()>> + Send + 'a>>;
}

impl<S: AsyncSink> DynAsyncSink for S {
    fn record_boxed<'a>(
        &'a mut self,
        reading: &'a Reading,
    ) -> Pin<Box<dyn Future<Output = io::Result<()>> + Send + 'a>> {
        Box::pin(self.record(reading))
    }
}

impl AsyncSink for dyn DynAsyncSink + '_ {
    fn record<'a>(
        &'a mut self,
        reading: &'a Reading,
    ) -> impl Future<Output = io::Result<()>> + Send + 'a {
        self.record_boxed(reading)
    }
}
~~~

~~~{.rust .reader-file data-path="src/async_ingest.rs"}
/// One delivery at a time. A pending destination applies backpressure before
/// another frame read. Earlier successful deliveries remain on failure.
///
/// Dropping a pending destination call can leave an external partial effect.
/// The current record has already been consumed from the decoder in that case.
pub async fn ingest_async<R, T, S>(
    decoder: &mut AsyncDecoder<R>,
    policy: &mut T,
    sink: &mut S,
) -> Result<usize, IngestError>
where
    R: AsyncRead + Unpin,
    T: Transform<Record = Reading, Error = ReadingError>,
    S: AsyncSink + ?Sized,
{
    let mut delivered = 0;
    while let Some(frame) = decoder.next_frame().await.map_err(IngestError::Framing)? {
        let reading = policy.transform(frame).map_err(IngestError::Record)?;
        sink.record(&reading)
            .await
            .map_err(IngestError::Destination)?;
        delivered += 1;
    }
    Ok(delivered)
}
~~~

~~~{.rust .reader-file data-path="src/async_ingest.rs"}
pub struct AsyncDestination<W>(W);

impl<W: AsyncWrite + Unpin> AsyncDestination<W> {
    pub fn new(writer: W) -> Self {
        Self(writer)
    }

    pub async fn finish(mut self) -> io::Result<W> {
        self.0.flush().await?;
        Ok(self.0)
    }
}

impl<W: AsyncWrite + Unpin + Send> AsyncSink for AsyncDestination<W> {
    async fn record<'a>(&'a mut self, reading: &'a Reading) -> io::Result<()> {
        crate::destination::check_line_sensor(&reading.sensor)?;
        let text = format!("{}={}\n", reading.sensor, reading.value);
        self.0.write_all(text.as_bytes()).await
    }
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
#[cfg(feature = "async-io")]
mod async_ingest;
#[cfg(feature = "async-io")]
pub use async_ingest::{AsyncDestination, AsyncSink, DynAsyncSink, ingest_async};
~~~

~~~rust
use sensor_ingest::{AsyncDecoder, AsyncSink, DynAsyncSink, Reading, Temperature, ingest_async};
use std::{future::Future, io, pin::pin, task::{Context, Poll, Waker}};

#[derive(Default)]
struct Count(usize);

impl AsyncSink for Count {
    async fn record<'a>(&'a mut self, _: &'a Reading) -> io::Result<()> {
        self.0 += 1;
        Ok(())
    }
}

fn main() {
    let mut count = Count::default();
    let mut decoder = AsyncDecoder::new(&b"\x00\x05lab=2\x00\x05lab=5"[..], 8);
    {
        let erased: &mut dyn DynAsyncSink = &mut count;
        let mut policy = Temperature;
        let mut work = pin!(ingest_async(&mut decoder, &mut policy, erased));
        let outcome = work.as_mut().poll(&mut Context::from_waker(Waker::noop()));
        assert!(matches!(outcome, Poll::Ready(Ok(2))));
    }
    assert_eq!(count.0, 2);
}
~~~

~~~rust,compile_fail,E0038
use sensor_ingest::AsyncSink;

fn erase(_: &mut dyn AsyncSink) {}

fn main() {}
~~~
