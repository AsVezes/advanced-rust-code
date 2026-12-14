use std::io::{self, Read};

use sensor_ingest::{
    Decoder, Destination, FrameError, HeaderError, IngestError, ReadingError, Temperature, ingest,
};

// Literal wire bytes keep the oracle independent of the library's encoder.
const ORDERED: &[u8] = b"\x00\x06lab=-2\x00\x06roof=7\x00\x05lab=3";
const FIRST: &[u8] = b"\x00\x06lab=-2";

struct Fragmented<'a> {
    remaining: &'a [u8],
    max_read: usize,
    interrupt_next: bool,
}

impl Read for Fragmented<'_> {
    fn read(&mut self, output: &mut [u8]) -> io::Result<usize> {
        if output.is_empty() {
            return Ok(0);
        }
        if self.interrupt_next {
            self.interrupt_next = false;
            return Err(io::ErrorKind::Interrupted.into());
        }
        self.interrupt_next = true;
        let requested = output.len().min(self.max_read);
        self.remaining.read(&mut output[..requested])
    }
}

fn run(input: &[u8], max_read: usize) -> (Result<usize, IngestError>, Vec<u8>) {
    let source = Fragmented {
        remaining: input,
        max_read,
        interrupt_next: true,
    };
    let mut decoder = Decoder::new(source, 8);
    let mut output = Destination::new(Vec::new());
    let result = ingest(&mut decoder, &mut Temperature, &mut output);
    (result, output.finish().unwrap())
}

#[test]
fn fragmenting_reads_and_retrying_interrupts_preserve_order() {
    for max_read in 1..=ORDERED.len() {
        let (result, written) = run(ORDERED, max_read);
        assert_eq!(result.unwrap(), 3, "maximum read length {max_read}");
        assert_eq!(written, b"lab=-2\nroof=7\nlab=3\n");
    }
}

#[test]
fn every_prefix_distinguishes_boundary_eof_from_partial_frames() {
    for end in 0..=FIRST.len() {
        let (result, written) = run(&FIRST[..end], 1);
        match end {
            0 => assert_eq!(result.unwrap(), 0),
            1 => assert!(matches!(
                result,
                Err(IngestError::Framing(FrameError::Truncated {
                    expected: 2,
                    received: 1,
                }))
            )),
            n if n == FIRST.len() => assert_eq!(result.unwrap(), 1),
            n => match result.unwrap_err() {
                IngestError::Framing(FrameError::Truncated {
                    expected: 6,
                    received,
                }) => assert_eq!(received, n - 2),
                other => panic!("prefix length {n}: unexpected result {other:?}"),
            },
        }
        let expected: &[u8] = if end == FIRST.len() { b"lab=-2\n" } else { b"" };
        assert_eq!(written, expected, "prefix length {end}");
    }
}

#[test]
fn framing_and_record_rejections_retain_only_prior_output() {
    let mut invalid_header = FIRST.to_vec();
    invalid_header.extend_from_slice(b"\x00\x09");
    let (result, written) = run(&invalid_header, 2);
    assert!(matches!(
        result,
        Err(IngestError::Framing(FrameError::InvalidLength(
            HeaderError::TooLarge { declared: 9, limit: 8 }
        )))
    ));
    assert_eq!(written, b"lab=-2\n");

    let mut invalid_record = FIRST.to_vec();
    invalid_record.extend_from_slice(b"\x00\x03bad\x00\x06roof=7");
    let (result, written) = run(&invalid_record, 2);
    assert!(matches!(
        result,
        Err(IngestError::Record(ReadingError::MissingSeparator))
    ));
    assert_eq!(written, b"lab=-2\n");
}
