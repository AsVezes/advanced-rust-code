~~~rust
use std::{cell::Cell, future::Future, pin::pin, task::{Context, Poll, Waker}};

async fn increment(count: &Cell<usize>) -> usize {
    count.set(count.get() + 1);
    count.get()
}

fn main() {
    let count = Cell::new(0);
    let task = increment(&count);
    assert_eq!(count.get(), 0);
    let mut task = pin!(task);
    assert_eq!(task.as_mut().poll(&mut Context::from_waker(Waker::noop())), Poll::Ready(1));
    assert_eq!(count.get(), 1);
}
~~~
