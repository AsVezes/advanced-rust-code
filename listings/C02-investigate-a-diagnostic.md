~~~rust,compile_fail,E0277
fn count(bytes: impl AsRef<[u8]>) -> usize {
    bytes.as_ref().len()
}

fn main() {
    let _ = count([0u16, 3]);
}
~~~

~~~rust
fn count(bytes: impl AsRef<[u8]>) -> usize {
    bytes.as_ref().len()
}

fn main() {
    assert_eq!(count(3u16.to_be_bytes()), 2);
}
~~~
