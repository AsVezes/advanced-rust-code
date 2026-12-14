~~~rust
use sensor_ingest::{Decoder, Reading, Sink, Temperature, ingest};
use std::io;

#[derive(Default)]
struct Count(usize);

impl Sink for Count {
    fn record(&mut self, _: &Reading) -> io::Result<()> {
        self.0 += 1;
        Ok(())
    }
}

fn main() {
    let mut counter = Count::default();
    let mut decoder = Decoder::new(&b"\x00\x05lab=2"[..], 8);
    let processed = ingest(&mut decoder, &mut Temperature, &mut counter).unwrap();
    assert_eq!((processed, counter.0), (1, 1));
}
~~~

~~~rust
use sensor_ingest::{Decoder, Reading, Sink, Temperature, ingest, sink_for};
use std::io;

#[derive(Default)]
struct Count {
    accepted: usize,
}

impl Sink for Count {
    fn record(&mut self, _: &Reading) -> io::Result<()> {
        self.accepted += 1;
        Ok(())
    }
}

fn deliver(destination: &mut dyn Sink) -> usize {
    let mut decoder = Decoder::new(&b"\x00\x05lab=2\x00\x05lab=5"[..], 8);
    ingest(&mut decoder, &mut Temperature, destination).unwrap()
}

fn main() {
    let mut count = Count::default();
    assert_eq!(deliver(&mut count), 2);
    assert_eq!(count.accepted, 2);

    let mut output = Vec::new();
    assert_eq!(deliver(sink_for(false, &mut output).as_mut()), 2);
    assert_eq!(output, b"lab=2\nlab=5\n");
}
~~~
