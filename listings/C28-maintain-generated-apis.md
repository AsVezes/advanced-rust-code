~~~rust
use sensor_ingest::{Reading, RecordSchema};

struct Manual;

impl RecordSchema for Manual {
    const FIELDS: &'static [&'static str] = &["sensor", "value"];
}

#[derive(RecordSchema)]
#[allow(dead_code)]
struct Generated<'a, T> {
    sensor: &'a str,
    #[record(rename = "value")]
    data: T,
}

fn main() {
    assert_eq!(Manual::FIELDS, Reading::FIELDS);
    assert_eq!(Generated::<u8>::FIELDS, Manual::FIELDS);
}
~~~
