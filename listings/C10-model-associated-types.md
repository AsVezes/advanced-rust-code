~~~{.rust .reader-file data-path="src/transform.rs"}
use std::num::ParseIntError;
use std::str::{self, Utf8Error};

pub trait Transform {
    type Record;
    type Error;

    fn transform(&mut self, frame: &[u8]) -> Result<Self::Record, Self::Error>;
}

pub struct Temperature;

#[derive(Debug, PartialEq, Eq)]
pub struct Reading {
    pub sensor: String,
    pub value: i32,
}

#[derive(Debug)]
pub enum ReadingError {
    Utf8(Utf8Error),
    MissingSeparator,
    EmptySensor,
    InvalidValue(ParseIntError),
}
~~~

~~~{.rust .reader-file data-path="src/transform.rs"}
impl Transform for Temperature {
    type Record = Reading;
    type Error = ReadingError;

    fn transform(&mut self, frame: &[u8]) -> Result<Reading, ReadingError> {
        let text = str::from_utf8(frame).map_err(ReadingError::Utf8)?;
        let (sensor, value) = text.split_once('=').ok_or(ReadingError::MissingSeparator)?;
        if sensor.is_empty() {
            return Err(ReadingError::EmptySensor);
        }
        Ok(Reading {
            sensor: sensor.to_owned(),
            value: value.parse().map_err(ReadingError::InvalidValue)?,
        })
    }
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod transform;
pub use transform::{Reading, ReadingError, Temperature, Transform};
~~~

~~~rust
use sensor_ingest::{Reading, Temperature, Transform};

fn read_temperature<T>(policy: &mut T, bytes: &[u8]) -> Result<Reading, T::Error>
where
    T: Transform<Record = Reading>,
{
    policy.transform(bytes)
}

fn main() {
    let reading = read_temperature(&mut Temperature, b"lab=-2").unwrap();
    assert_eq!(reading.sensor, "lab");
    assert_eq!(reading.value, -2);
}
~~~

~~~rust,compile_fail,E0271
use sensor_ingest::{Temperature, Transform};

fn requires_text<T: Transform<Record = String>>(_: T) {}

fn main() {
    requires_text(Temperature);
}
~~~

~~~rust
struct Header([u8; 2]);

trait DecodeAs<T = u16> {
    fn decode(&self) -> T;
}

impl DecodeAs for Header {
    fn decode(&self) -> u16 {
        u16::from_be_bytes(self.0)
    }
}

impl DecodeAs<String> for Header {
    fn decode(&self) -> String {
        format!("{:02x}{:02x}", self.0[0], self.0[1])
    }
}

fn length<D: DecodeAs>(value: &D) -> u16 {
    value.decode()
}

fn main() {
    let header = Header([1, 2]);
    assert_eq!(length(&header), 258);
    let numeric = <Header as DecodeAs<u16>>::decode(&header);
    let text = <Header as DecodeAs<String>>::decode(&header);
    assert_eq!((numeric, text.as_str()), (258, "0102"));
}
~~~

~~~rust
use std::fmt::{Debug, Display};

#[derive(Debug)]
struct Header;

trait Schema: Debug {
    type Record: Display;
    const PREFIX_BYTES: usize;
}

impl Schema for Header {
    type Record = u16;
    const PREFIX_BYTES: usize = 2;
}

fn render<S: Schema>(schema: &S, value: S::Record) -> String {
    format!("{schema:?}({}): {value}", S::PREFIX_BYTES)
}

fn unsigned_schema<S: Schema<Record: Into<u64>>>(value: S::Record) -> u64 {
    value.into()
}

fn main() {
    assert_eq!(render(&Header, 258), "Header(2): 258");
    assert_eq!(unsigned_schema::<Header>(258), 258);
}
~~~
