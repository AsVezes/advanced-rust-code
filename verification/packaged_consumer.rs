use sensors::RecordSchema;

struct Manual;
impl RecordSchema for Manual {
    const FIELDS: &'static [&'static str] = &["sensor", "value"];
}

#[cfg(feature = "extended")]
#[derive(RecordSchema)]
#[allow(dead_code)]
struct Generated {
    sensor: String,
    value: i32,
}

fn main() {
    assert_eq!(Manual::FIELDS, sensors::Reading::FIELDS);
    assert_eq!(sensors::payload_length([0, 3], 3), Ok(3));

    #[cfg(feature = "report")]
    assert_eq!(sensors::Summary { delivered: 3 }.to_string(), "3 records delivered");

    #[cfg(feature = "extended")]
    {
        use std::{future::Future, pin::pin, task::{Context, Poll, Waker}};
        let mut decoder = sensors::AsyncDecoder::new(&b"\x00\x01x"[..], 1);
        let mut next = pin!(decoder.next_frame());
        assert!(matches!(
            next.as_mut().poll(&mut Context::from_waker(Waker::noop())),
            Poll::Ready(Ok(Some(b"x")))
        ));
        assert_eq!(Generated::FIELDS, Manual::FIELDS);
    }
}
