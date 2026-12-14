~~~rust,compile_fail,E0004
use sensor_ingest::IngestError;

fn category(error: IngestError) -> &'static str {
    match error {
        IngestError::Framing(_) => "framing",
        IngestError::Record(_) => "record",
        IngestError::Destination(_) => "destination",
    }
}

fn main() {}
~~~
