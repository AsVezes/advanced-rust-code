~~~rust
use std::{future::{Future, poll_fn}, pin::pin, task::{Context, Poll, Waker}};

#[derive(Default)]
struct Output {
    accepted: Vec<u8>,
    offset: usize,
    quota: usize,
}

async fn write_frame(output: &mut Output, data: &[u8]) {
    poll_fn(|_| {
        while output.offset < data.len() {
            if output.quota == 0 {
                return Poll::Pending;
            }
            output.accepted.push(data[output.offset]);
            output.offset += 1;
            output.quota -= 1;
        }
        Poll::Ready(())
    }).await
}

fn main() {
    let data = b"abc";
    let mut output = Output { quota: 1, ..Output::default() };
    let mut context = Context::from_waker(Waker::noop());

    {
        let mut attempt = pin!(write_frame(&mut output, data));
        assert!(attempt.as_mut().poll(&mut context).is_pending());
    }
    assert_eq!(output.accepted, b"a");
    assert_eq!(output.offset, 1);

    output.quota = 2;
    {
        let mut retry = pin!(write_frame(&mut output, data));
        assert!(retry.as_mut().poll(&mut context).is_ready());
    }
    assert_eq!(output.accepted, data);
}
~~~

~~~{.rust .reader-file data-path="tests/reservation.rs"}
use std::{
    future::Future,
    pin::pin,
    task::{Context, Poll, Waker},
};
use tokio::sync::mpsc;

#[test]
fn dropping_a_reservation_preserves_work_and_capacity() {
    let (send, mut recv) = mpsc::channel(1);
    send.try_send(String::from("A")).unwrap();
    let b = String::from("B");
    let mut cx = Context::from_waker(Waker::noop());

    {
        let mut reservation = pin!(send.reserve());
        assert!(reservation.as_mut().poll(&mut cx).is_pending());
    }
    assert_eq!(b, "B");
    assert_eq!(recv.try_recv().unwrap(), "A");
    assert_eq!(recv.try_recv(), Err(mpsc::error::TryRecvError::Empty));

    {
        let mut reservation = pin!(send.reserve());
        let Poll::Ready(Ok(permit)) = reservation.as_mut().poll(&mut cx) else {
            panic!("the slot is free");
        };
        drop(permit);
    }
    send.try_send(b).unwrap();
    assert_eq!(recv.try_recv().unwrap(), "B");
}

#[test]
fn closing_admission_does_not_revoke_an_existing_permit() {
    let (send, mut recv) = mpsc::channel(2);
    let permit = send.try_reserve().unwrap();
    recv.close();
    assert!(matches!(
        send.try_reserve(),
        Err(mpsc::error::TrySendError::Closed(()))
    ));
    permit.send("admitted with a preexisting permit");
    assert_eq!(recv.try_recv().unwrap(), "admitted with a preexisting permit");
    assert_eq!(recv.try_recv(), Err(mpsc::error::TryRecvError::Disconnected));
}
~~~
