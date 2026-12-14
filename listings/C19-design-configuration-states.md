~~~{.rust .reader-file data-path="src/config.rs"}
use std::io::Read;

use crate::Decoder;

pub struct NeedsLimit;
pub struct WithLimit(usize);
pub struct DecoderBuilder<S>(S);

impl DecoderBuilder<NeedsLimit> {
    pub fn new() -> Self {
        Self(NeedsLimit)
    }

    pub fn limit(self, bytes: usize) -> Result<DecoderBuilder<WithLimit>, InvalidLimit> {
        if !(1..=usize::from(u16::MAX)).contains(&bytes) {
            return Err(InvalidLimit(bytes));
        }
        Ok(DecoderBuilder(WithLimit(bytes)))
    }
}

impl Default for DecoderBuilder<NeedsLimit> {
    fn default() -> Self {
        Self::new()
    }
}

impl DecoderBuilder<WithLimit> {
    pub fn open<R: Read>(self, input: R) -> Decoder<R> {
        Decoder::new(input, self.0.0)
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct InvalidLimit(pub usize);
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod config;
pub use config::{DecoderBuilder, InvalidLimit, NeedsLimit, WithLimit};
~~~

~~~rust
use sensor_ingest::DecoderBuilder;

fn main() {
    let pending = DecoderBuilder::new();
    let configured = pending.limit(8).expect("limit within range");
    let mut decoder = configured.open(&b"\x00\x01a"[..]);
    assert_eq!(decoder.next_frame().unwrap(), Some(&b"a"[..]));
    assert!(DecoderBuilder::new().limit(0).is_err());
}
~~~

~~~rust,compile_fail,E0599
use sensor_ingest::DecoderBuilder;

fn main() {
    let builder = DecoderBuilder::new();
    let _ = builder.open(&b""[..]);
}
~~~

~~~rust
use sensor_ingest::Decoder;
use std::io::Read;
use std::num::NonZeroU16;

mod policy {
    use super::NonZeroU16;

    pub struct CheckedLimit(NonZeroU16);

    impl TryFrom<usize> for CheckedLimit {
        type Error = &'static str;

        fn try_from(raw: usize) -> Result<Self, Self::Error> {
            u16::try_from(raw)
                .ok()
                .and_then(NonZeroU16::new)
                .map(Self)
                .ok_or("limit must be between 1 and 65535")
        }
    }

    impl CheckedLimit {
        pub fn get(&self) -> usize {
            usize::from(self.0.get())
        }
    }
}

use policy::CheckedLimit;

fn decoder<R: Read>(input: R, limit: CheckedLimit) -> Decoder<R> {
    Decoder::new(input, limit.get())
}

fn main() {
    assert!(CheckedLimit::try_from(0).is_err());
    assert!(CheckedLimit::try_from(usize::from(u16::MAX)).is_ok());
    let limit = CheckedLimit::try_from(8).unwrap();
    let mut reader = decoder(&b"\x00\x01a"[..], limit);
    assert_eq!(reader.next_frame().unwrap(), Some(&b"a"[..]));
}
~~~
