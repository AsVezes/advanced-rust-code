~~~{.rust .reader-append data-path="src/destination.rs"}
/// A sink receives one already-validated record at a time.
pub trait Sink {
    fn record(&mut self, reading: &crate::Reading) -> io::Result<()>;
}

impl<W: Write> Sink for Destination<W> {
    fn record(&mut self, reading: &crate::Reading) -> io::Result<()> {
        check_line_sensor(&reading.sensor)?;
        writeln!(self.writer, "{}={}", reading.sensor, reading.value)
    }
}

pub(crate) fn check_line_sensor(name: &str) -> io::Result<()> {
    if name.is_empty() || name.contains('=') || name.chars().any(char::is_control) {
        Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "invalid line-format sensor name",
        ))
    } else {
        Ok(())
    }
}
~~~

~~~{.rust .reader-append data-path="src/destination.rs"}
pub fn sink_for<'a>(silent: bool, collected: &'a mut Vec<u8>) -> Box<dyn Sink + 'a> {
    if silent {
        Box::new(Destination::new(io::sink()))
    } else {
        Box::new(Destination::new(collected))
    }
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
pub use destination::{Sink, sink_for};
~~~

~~~rust
use sensor_ingest::{Reading, sink_for};

fn main() {
    let reading = Reading { sensor: "lab".into(), value: -2 };
    let mut output = Vec::new();
    sink_for(true, &mut output).record(&reading).unwrap();
    sink_for(false, &mut output).record(&reading).unwrap();
    assert_eq!(output, b"lab=-2\n");
}
~~~

~~~rust,compile_fail,E0038
trait Sink {
    fn record<T: std::fmt::Debug>(&mut self, value: T);
}

fn keep(_: Box<dyn Sink>) {}

fn main() {}
~~~

~~~rust
trait Named {
    fn name(&self) -> &'static str;
}

trait Readout: Named {
    type Value;

    fn read(&self) -> Self::Value;

    fn collect_into<T: Extend<Self::Value>>(&self, result: &mut T)
    where
        Self: Sized,
    {
        result.extend([self.read()]);
    }
}

struct Sensor;

impl Named for Sensor {
    fn name(&self) -> &'static str { "temperature" }
}

impl Readout for Sensor {
    type Value = i32;
    fn read(&self) -> i32 { -2 }
}

fn main() {
    let sensor = Sensor;
    let mut values = Vec::new();
    sensor.collect_into(&mut values);
    assert_eq!(values, [-2]);

    let readout: &dyn Readout<Value = i32> = &sensor;
    assert_eq!(readout.read(), -2);

    let named: &dyn Named = readout;
    assert_eq!(named.name(), "temperature");
}
~~~

~~~rust
use sensor_ingest::{Destination, Reading, Sink};
use std::io::ErrorKind;

fn main() {
    let mut output = Destination::new(Vec::new());
    output.record(&Reading { sensor: "roof".into(), value: 3 }).unwrap();
    let invalid = Reading { sensor: "floor\nceiling".into(), value: 7 };
    assert_eq!(output.record(&invalid).unwrap_err().kind(), ErrorKind::InvalidInput);
    assert_eq!(output.finish().unwrap(), b"roof=3\n");
}
~~~
