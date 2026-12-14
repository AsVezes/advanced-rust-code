~~~rust
use sensor_ingest::{Reading, ReadingError, Temperature, Transform};

fn parse_batch<'a>(
    inputs: impl Iterator<Item = &'a [u8]>,
) -> impl Iterator<Item = Result<Reading, ReadingError>> {
    let mut policy = Temperature;
    inputs.map(move |bytes| policy.transform(bytes))
}

fn main() {
    let inputs: [&[u8]; 3] = [b"lab=2", b"invalid", b"lab=5"];
    let mut parsed = parse_batch(inputs.into_iter());
    assert_eq!(parsed.next().unwrap().unwrap().value, 2);
    assert!(matches!(parsed.next(), Some(Err(ReadingError::MissingSeparator))));
    assert_eq!(parsed.next().unwrap().unwrap().value, 5);
    assert!(parsed.next().is_none());
    assert!(parse_batch(inputs.into_iter()).collect::<Result<Vec<_>, _>>().is_err());
}
~~~

~~~rust
use std::iter::{Fuse, FusedIterator};

struct Accepted<I> {
    input: Fuse<I>,
    rejected: usize,
}

impl<I, T, E> Iterator for Accepted<I>
where
    I: Iterator<Item = Result<T, E>>,
{
    type Item = T;

    fn next(&mut self) -> Option<T> {
        for item in self.input.by_ref() {
            match item {
                Ok(value) => return Some(value),
                Err(_) => self.rejected += 1,
            }
        }
        None
    }

    fn size_hint(&self) -> (usize, Option<usize>) {
        (0, self.input.size_hint().1)
    }
}

impl<I, T, E> FusedIterator for Accepted<I>
where
    I: Iterator<Item = Result<T, E>>,
{}

fn main() {
    let input = [Ok(2), Err("bad"), Ok(5)];
    let mut good = Accepted { input: input.into_iter().fuse(), rejected: 0 };
    assert_eq!(good.size_hint(), (0, Some(3)));
    assert_eq!(good.next(), Some(2));
    assert_eq!(good.rejected, 0);
    assert_eq!(good.next(), Some(5));
    assert_eq!(good.rejected, 1);
    assert_eq!(good.next(), None);
    assert_eq!(good.next(), None);

    let mut values = input.into_iter();
    assert!(values.try_fold(0, |sum, item| item.map(|n| sum + n)).is_err());
    assert_eq!(values.next(), Some(Ok(5)));
}
~~~

~~~rust
fn revival() -> impl Iterator<Item = u8> {
    let mut step = 0;
    std::iter::from_fn(move || {
        step += 1;
        match step {
            1 => Some(3),
            3 => Some(7),
            _ => None,
        }
    })
}

fn main() {
    let mut raw = revival();
    assert_eq!(raw.next(), Some(3));
    assert_eq!(raw.next(), None);
    assert_eq!(raw.next(), Some(7));

    let mut fused = revival().fuse();
    assert_eq!(fused.next(), Some(3));
    assert_eq!(fused.next(), None);
    assert_eq!(fused.next(), None);
}
~~~
