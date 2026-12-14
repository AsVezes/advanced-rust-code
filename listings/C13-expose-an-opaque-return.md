~~~rust
fn nonempty<'a>(frames: &'a [&'a [u8]]) -> impl Iterator<Item = &'a [u8]> {
    frames.iter().copied().filter(|frame| !frame.is_empty())
}

fn main() {
    let frames: [&[u8]; 3] = [b"a", b"", b"bc"];
    assert_eq!(nonempty(&frames).map(<[u8]>::len).sum::<usize>(), 3);
}
~~~

~~~rust,compile_fail,E0308
fn indices(small: bool) -> impl Iterator<Item = usize> {
    if small {
        0..1
    } else {
        [0, 1, 2].into_iter()
    }
}

fn main() {}
~~~

~~~rust
fn lengths(input: &[u8]) -> impl Iterator<Item = usize> + use<> {
    0..input.len()
}

fn main() {
    let result;
    {
        let input = vec![0; 3];
        result = lengths(&input);
    }
    assert_eq!(result.collect::<Vec<_>>(), [0, 1, 2]);
}
~~~

~~~rust,compile_fail,E0597
fn lengths(input: &[u8]) -> impl Iterator<Item = usize> {
    0..input.len()
}

fn main() {
    let result;
    {
        let input = vec![0; 3];
        result = lengths(&input);
    }
    assert_eq!(result.count(), 3);
}
~~~

~~~rust,compile_fail,E0277
use std::rc::Rc;

fn records() -> impl Iterator<Item = usize> {
    std::iter::once(Rc::new(3_usize)).map(|count| *count)
}

fn main() {
    let items = records();
    let worker = std::thread::spawn(move || items.sum::<usize>());
    assert_eq!(worker.join().unwrap(), 3);
}
~~~

~~~rust
trait Positions {
    fn positions(&self) -> impl Iterator<Item = usize>;
}

struct Forward;
struct Reverse;

impl Positions for Forward {
    fn positions(&self) -> impl Iterator<Item = usize> {
        0..3
    }
}

impl Positions for Reverse {
    fn positions(&self) -> impl Iterator<Item = usize> {
        (0..3).rev()
    }
}

fn first(p: &impl Positions) -> usize {
    p.positions().next().unwrap()
}

fn main() {
    assert_eq!(first(&Forward), 0);
    assert_eq!(first(&Reverse), 2);
}
~~~
