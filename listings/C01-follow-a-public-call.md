~~~rust,compile_fail,E0603
use sensor_ingest::frame::payload_length;

fn main() {
    assert_eq!(payload_length([0, 3], 8), Ok(3));
}
~~~

~~~rust
use sensor_ingest::{HeaderError, payload_length};

fn main() {
    assert_eq!(payload_length([0, 8], 8), Ok(8));
    assert_eq!(
        payload_length([1, 0], 255),
        Err(HeaderError::TooLarge { declared: 256, limit: 255 })
    );
}
~~~
