~~~{.rust .reader-append data-path="src/frame.rs"}
/// Encode one nonempty payload with the same size rules used by the decoder.
pub fn encode_frame(payload: &[u8], limit: usize) -> Result<Vec<u8>, HeaderError> {
    let declared = payload.len();
    let limit = limit.min(usize::from(u16::MAX));
    if declared > limit {
        return Err(HeaderError::TooLarge { declared, limit });
    }
    if declared == 0 {
        return Err(HeaderError::Empty);
    }
    let mut output = Vec::with_capacity(2 + declared);
    output.extend_from_slice(&(declared as u16).to_be_bytes());
    output.extend_from_slice(payload);
    Ok(output)
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
pub use frame::encode_frame;
~~~

~~~rust
use sensor_ingest::{Decoder, encode_frame};

fn main() {
    let encoded = encode_frame(b"lab=-2", 8).unwrap();
    assert_eq!(encoded, b"\x00\x06lab=-2");
    let mut decoder = Decoder::new(encoded.as_slice(), 8);
    assert_eq!(decoder.next_frame().unwrap(), Some(&b"lab=-2"[..]));
    assert_eq!(decoder.next_frame().unwrap(), None);
}
~~~

~~~rust
use std::mem::{align_of_val, size_of_val};

fn main() {
    let data = [1u8, 2, 3];
    let view: &[u8] = &data;
    assert_eq!(size_of_val(view), 3);
    assert_eq!(align_of_val(view), 1);
    assert_eq!(size_of_val(&()), 0);
}
~~~

~~~rust
use std::mem::{align_of, offset_of, size_of};
use std::num::NonZeroU16;

#[repr(C)]
struct Header {
    tag: u8,
    length: u16,
}

#[repr(transparent)]
struct Length(u16);

fn stored_bytes<T: ?Sized>(value: &T) -> usize {
    std::mem::size_of_val(value)
}

fn main() {
    let length_offset = 1_usize.next_multiple_of(align_of::<u16>());
    assert_eq!(offset_of!(Header, length), length_offset);
    assert_eq!(size_of::<Header>(), (length_offset + 2).next_multiple_of(align_of::<Header>()));
    assert_eq!(size_of::<Length>(), size_of::<u16>());
    assert_eq!(align_of::<Length>(), align_of::<u16>());
    assert_eq!(size_of::<Option<NonZeroU16>>(), size_of::<NonZeroU16>());

    let bytes: &[u8] = b"abc";
    assert_eq!(stored_bytes(bytes), 3);
}
~~~

~~~rust,compile_fail,E0793
#[repr(C, packed)]
struct Header {
    tag: u8,
    length: u16,
}

fn main() {
    let header = Header { tag: 1, length: 8 };
    let _view = &header.length;
}
~~~

~~~rust
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

static RELEASED: AtomicUsize = AtomicUsize::new(0);
struct Token;
impl Drop for Token {
    fn drop(&mut self) {
        RELEASED.fetch_add(1, Relaxed);
    }
}

fn main() {
    let tokens = [Token, Token, Token];
    assert_eq!(std::mem::size_of_val(&tokens), 0);
    drop(tokens);
    assert_eq!(RELEASED.load(Relaxed), 3);
}
~~~
