~~~rust
use sensor_ingest::{Decoder, encode_frame};

macro_rules! frame_cases {
    ($($payload:expr => $expected:expr),+ $(,)?) => {{
        $(
            let input = encode_frame($payload, 8).expect(stringify!($payload));
            let mut decoder = Decoder::new(input.as_slice(), 8);
            assert_eq!(
                decoder.next_frame().unwrap(),
                Some($expected),
                "fixture {}",
                stringify!($payload)
            );
        )+
    }};
}

fn main() {
    frame_cases! {
        b"a" => &b"a"[..],
        b"lab=-2" => &b"lab=-2"[..],
    }
}
~~~

~~~rust,compile_fail,local ambiguity
macro_rules! split {
    ($($prefix:ident)* $last:ident) => { () };
}

fn main() {
    split!(sensor);
}
~~~

~~~rust
pub fn twice(value: usize) -> usize { value * 2 }

#[macro_export]
macro_rules! scaled {
    ($value:expr) => {{
        let tmp = $value;
        $crate::twice(tmp)
    }};
}

fn main() {
    let mut tmp = 2;
    let result = scaled!({ tmp += 1; tmp });
    assert_eq!((result, tmp), (6, 3));
}
~~~

~~~text
macro_rules! classify {
    ($value:expr) => { "expression" };
    (const $value:expr) => { "const-prefixed" };
}

fn main() {
    println!("{}", classify!(const { 7 }));
}
~~~
