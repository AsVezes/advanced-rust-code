~~~rust,part,1/2
use std::{
    future::Future,
    pin::pin,
    sync::mpsc::{TryRecvError, channel},
    task::{Context, Poll, Waker},
    thread,
};

fn demonstrate(isolated: bool) {
    let (entered_tx, entered_rx) = channel();
    let (gate_tx, gate_rx) = channel();
    let (progress_tx, progress_rx) = channel();

    thread::scope(|scope| {
        let driver = scope.spawn(move || {
            let block = move || {
                entered_tx.send(()).unwrap();
                gate_rx.recv().unwrap();
            };
            let worker = if isolated {
                Some(thread::spawn(block))
            } else {
                let mut blocking_future = pin!(async { block() });
                assert_eq!(
                    blocking_future.as_mut().poll(&mut Context::from_waker(Waker::noop())),
                    Poll::Ready(())
                );
                None
            };

            let mut second_task = pin!(async { progress_tx.send(()).unwrap() });
            assert_eq!(
                second_task.as_mut().poll(&mut Context::from_waker(Waker::noop())),
                Poll::Ready(())
            );
            if let Some(worker) = worker {
                worker.join().unwrap();
            }
        });
~~~

~~~rust,part,2/2

        entered_rx.recv().unwrap();
        if isolated {
            progress_rx.recv().unwrap();
            gate_tx.send(()).unwrap();
        } else {
            assert_eq!(progress_rx.try_recv(), Err(TryRecvError::Empty));
            gate_tx.send(()).unwrap();
            progress_rx.recv().unwrap();
        }
        driver.join().unwrap();
    });
}

fn main() {
    demonstrate(false);
    demonstrate(true);
}
~~~

~~~rust,compile_fail,future cannot be sent between threads safely
use std::{future::pending, rc::Rc};

fn requires_send(_: impl Send) {}

fn main() {
    requires_send(async {
        let local = Rc::new(3);
        pending::<()>().await;
        assert_eq!(*local, 3);
    });
}
~~~

~~~rust
use std::{future::pending, rc::Rc};

fn requires_send(_: impl Send) {}

fn main() {
    requires_send(async {
        {
            let local = Rc::new(3);
            assert_eq!(*local, 3);
        }
        pending::<()>().await;
    });
}
~~~
