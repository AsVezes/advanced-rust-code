~~~{.rust .reader-file data-path="src/report.rs"}
use std::fmt::{self, Display};

pub struct Summary {
    pub delivered: usize,
}

impl Display for Summary {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{} records delivered", self.delivered)
    }
}
~~~

~~~{.toml .reader-file data-path="Cargo.toml"}
[package]
name = "sensor-ingest"
version = "0.1.0"
edition = "2024"
publish = false

[features]
default = ["reporting"]
reporting = []
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
#[cfg(feature = "reporting")]
mod report;
#[cfg(feature = "reporting")]
pub use report::Summary;
~~~

~~~rust
use sensor_ingest::Summary;

fn main() {
    assert_eq!(Summary { delivered: 3 }.to_string(), "3 records delivered");
}
~~~

~~~rust,compile_fail,E0433
#[cfg(any())]
mod reporting {
    pub fn show() {}
}

fn main() {
    if cfg!(any()) {
        reporting::show();
    }
}
~~~
