~~~rust
fn clear(bytes: &mut [u8]) {
    bytes.fill(0);
}

fn main() {
    let mut data = *b"abcd";
    let whole = &mut data[..];
    clear(&mut whole[..2]);
    whole[2] = b'Z';
    assert_eq!(data, [0, 0, b'Z', b'd']);
}
~~~

~~~rust,compile_fail,E0499
fn main() {
    let mut data = *b"abcd";
    let header = &mut data[..2];
    let payload = &mut data[2..];
    header[0] = 0;
    payload[0] = 1;
}
~~~

~~~rust
fn main() {
    let mut data = *b"abcd";
    let (header, payload) = data.split_at_mut(2);
    header[0] = 0;
    payload[0] = 1;
    assert_eq!(data, [0, b'b', 1, b'd']);
}
~~~

~~~rust
struct State {
    index: usize,
    bytes: [u8; 2],
}

fn write_byte(state: &mut State, byte: u8) -> bool {
    let State { index, bytes } = state;
    let Some(slot) = bytes.get_mut(*index) else {
        return false;
    };
    *slot = byte;
    *index += 1;
    true
}

fn main() {
    let mut state = State { index: 0, bytes: [0; 2] };
    assert!(write_byte(&mut state, b'a'));
    assert!(write_byte(&mut state, b'b'));
    assert!(!write_byte(&mut state, b'c'));
    assert_eq!(state.index, 2);
    assert_eq!(state.bytes, *b"ab");
}
~~~

~~~rust,compile_fail,E0502
fn main() {
    let mut bytes = vec![1_u8, 2];
    let mut observations = bytes.iter();
    assert_eq!(observations.next(), Some(&1));
    bytes.push(3);
    assert_eq!(observations.next(), Some(&2));
}
~~~

~~~rust
fn main() {
    let mut bytes = vec![9_usize];
    bytes.push(bytes.len());
    assert_eq!(bytes, [9, 1]);
}
~~~

~~~rust,compile_fail,E0502
fn main() {
    let mut bytes = vec![9_usize];
    Vec::push(&mut bytes, bytes.len());
}
~~~

~~~rust,compile_fail,E0382
fn use_value<T>(_value: T) {}

fn main() {
    let mut bytes = [0_u8, 0];
    let slice: &mut [u8] = &mut bytes;
    use_value(slice);
    slice[0] = 3;
}
~~~
