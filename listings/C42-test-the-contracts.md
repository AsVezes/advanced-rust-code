~~~{.rust .reader-file data-path="tests/framing_boundary.rs"}
use sensor_ingest::{AsyncDecoder, Decoder, FrameError};

#[test]
fn one_payload_byte_before_eof_is_not_a_frame() {
    let bytes = &b"\x00\x03a"[..];
    let mut blocking = Decoder::new(bytes, 8);
    assert!(matches!(
        blocking.next_frame(),
        Err(FrameError::Truncated { expected: 3, received: 1 })
    ));
    assert!(blocking.next_frame().unwrap().is_none());
    tokio::runtime::Builder::new_current_thread()
        .build()
        .unwrap()
        .block_on(async {
            let mut decoder = AsyncDecoder::new(bytes, 8);
            assert!(matches!(
                decoder.next_frame().await,
                Err(FrameError::Truncated { expected: 3, received: 1 })
            ));
            assert!(decoder.next_frame().await.unwrap().is_none());
        });
}
~~~
