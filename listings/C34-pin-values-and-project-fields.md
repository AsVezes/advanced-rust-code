~~~rust,compile_fail,E0277
use std::{marker::PhantomPinned, pin::Pin};

struct Fixed {
    _pin: PhantomPinned,
}

fn main() {
    let pinned = Box::pin(Fixed { _pin: PhantomPinned });
    let _heap_box = Pin::into_inner(pinned);
}
~~~

~~~rust
use std::{future::{Future, poll_fn}, pin::{Pin, pin}, task::{Context, Poll, Waker}};

async fn batch() -> usize {
    let bytes = [1_u8, 2, 3];
    let view = &bytes[..];
    let mut yielded = false;
    poll_fn(|context| {
        if yielded {
            Poll::Ready(())
        } else {
            yielded = true;
            context.waker().wake_by_ref();
            Poll::Pending
        }
    }).await;
    view.len()
}

fn observe<F: Future>(
    child: Pin<&mut Option<F>>,
    count: &mut usize,
    context: &mut Context<'_>,
) -> Poll<F::Output> {
    *count += 1;
    child.as_pin_mut().expect("child present").poll(context)
}

fn main() {
    let mut child = pin!(Some(batch()));
    let mut polls = 0;
    let mut cx = Context::from_waker(Waker::noop());
    assert_eq!(observe(child.as_mut(), &mut polls, &mut cx), Poll::Pending);
    assert_eq!(observe(child.as_mut(), &mut polls, &mut cx), Poll::Ready(3));
    assert_eq!(polls, 2);
}
~~~

~~~rust
use std::{cell::RefCell, marker::PhantomPinned};

struct Fixed<'a> {
    id: u8,
    log: &'a RefCell<Vec<u8>>,
    _pin: PhantomPinned,
}

impl Drop for Fixed<'_> {
    fn drop(&mut self) {
        self.log.borrow_mut().push(self.id);
    }
}

fn main() {
    let log = RefCell::new(Vec::new());
    {
        let mut pinned = Box::pin(Fixed { id: 1, log: &log, _pin: PhantomPinned });
        pinned.as_mut().set(Fixed { id: 2, log: &log, _pin: PhantomPinned });
        assert_eq!(*log.borrow(), [1]);
    }
    assert_eq!(*log.borrow(), [1, 2]);
}
~~~
