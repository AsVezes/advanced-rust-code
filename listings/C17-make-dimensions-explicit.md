~~~rust
fn combine<const N: usize>(left: [u8; N], right: [u8; N]) -> [u16; N] {
    std::array::from_fn(|i| u16::from(left[i]) + u16::from(right[i]))
}

fn main() {
    assert_eq!(combine([1, 2], [3, 4]), [4, 6]);
    assert_eq!(combine([1; 4], [3; 4]), [4; 4]);
}
~~~

~~~rust,compile_fail,E0308
fn combine<const N: usize>(left: [u8; N], right: [u8; N]) {
    let _ = (left, right);
}

fn main() {
    combine([1; 2], [1; 4]);
}
~~~

~~~rust
struct Block<const N: usize>([u8; N]);

impl<const N: usize> Block<N> {
    const WIDTH: usize = N;

    const fn repeated(byte: u8) -> Self {
        Self([byte; N])
    }
}

const PREFIX: Block<2> = Block::repeated(0);

fn main() {
    let byte = std::hint::black_box(7);
    let data = Block::<4>::repeated(byte);
    assert_eq!(data.0, [7; 4]);
    assert_eq!(PREFIX.0, [0; 2]);
    assert_eq!(Block::<4>::WIDTH, 4);
}
~~~

~~~rust,compile_fail,generic parameters may not be used in const operations
struct WithTag<const N: usize> {
    bytes: [u8; N + 1],
}

fn main() {}
~~~
