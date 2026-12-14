~~~{.rust .reader-file data-path="src/view.rs"}
/// The returned bytes borrow from frame alone.
pub fn limit_view<'frame>(frame: &'frame [u8], limit: &usize) -> &'frame [u8] {
    &frame[..frame.len().min(*limit)]
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod view;
pub use view::limit_view;
~~~

~~~rust,compile_fail,E0597
fn limit_view<'a>(frame: &'a [u8], limit: &'a usize) -> &'a [u8] {
    &frame[..frame.len().min(*limit)]
}

fn main() {
    let data = *b"abc";
    let view;
    {
        let limit = 2;
        view = limit_view(&data, &limit);
    }
    assert_eq!(view, b"ab");
}
~~~

~~~rust
use sensor_ingest::limit_view;

fn main() {
    let data = *b"abc";
    let view;
    {
        let limit = 2;
        view = limit_view(&data, &limit);
    }
    assert_eq!(view, b"ab");
}
~~~

~~~rust,compile_fail,E0106
fn select(left: &[u8], right: &[u8], use_left: bool) -> &[u8] {
    if use_left { left } else { right }
}

fn main() {
    assert_eq!(select(b"a", b"b", true), b"a");
}
~~~

~~~rust
fn either<'a>(left: &'a [u8], right: &'a [u8], use_left: bool) -> &'a [u8] {
    if use_left { left } else { right }
}

struct Policy(usize);

impl Policy {
    fn project<'frame>(&self, frame: &'frame [u8]) -> &'frame [u8] {
        &frame[..frame.len().min(self.0)]
    }
}

fn main() {
    let data = *b"abc";
    let tail = *b"z";
    assert_eq!(either(&data, &tail, false), b"z");

    let kept;
    {
        let policy = Policy(2);
        kept = policy.project(&data);
    }
    assert_eq!(kept, b"ab");
}
~~~

~~~rust
struct Frame<'data>(&'data [u8]);

impl<'data> Frame<'data> {
    fn data(&self) -> &'data [u8] {
        self.0
    }
}

fn shorten<'long: 'short, 'short>(bytes: &'long [u8], _: &'short ()) -> &'short [u8] {
    bytes
}

fn main() {
    let data = *b"abc";
    let extracted;
    {
        let view = Frame(&data);
        extracted = view.data();
    }
    let marker = ();
    assert_eq!(shorten(extracted, &marker), b"abc");
}
~~~

~~~rust,compile_fail,E0597
use sensor_ingest::limit_view;

fn main() {
    let view;
    {
        let data = *b"abc";
        view = limit_view(&data, &2);
    }
    assert_eq!(view, b"ab");
}
~~~

~~~rust
enum Selection<'left, 'right> {
    Left(&'left [u8]),
    Right(&'right [u8]),
}

fn choose<'left, 'right>(
    left: &'left [u8],
    right: &'right [u8],
    use_left: bool,
) -> Selection<'left, 'right> {
    if use_left { Selection::Left(left) } else { Selection::Right(right) }
}

fn main() {
    let left = *b"long";
    let retained;
    {
        let temporary = [42];
        retained = match choose(&left, &temporary, true) {
            Selection::Left(bytes) => bytes,
            Selection::Right(bytes) => {
                assert_eq!(bytes, &[42]);
                return;
            }
        };
    }
    assert_eq!(retained, b"long");
}
~~~
