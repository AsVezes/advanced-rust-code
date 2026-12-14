~~~{.rust .reader-file data-path="src/destination.rs"}
use std::io::{self, Write};

/// A destination that requires an explicit call to finish for flush errors.
pub struct Destination<W> {
    writer: W,
}

impl<W: Write> Destination<W> {
    pub fn new(writer: W) -> Self {
        Self { writer }
    }

    pub fn finish(mut self) -> io::Result<W> {
        self.writer.flush()?;
        Ok(self.writer)
    }
}
~~~

~~~{.rust .reader-append data-path="src/lib.rs"}
mod destination;
pub use destination::Destination;
~~~

~~~rust
use std::cell::Cell;

struct InFlight<'a>(&'a Cell<usize>);

impl Drop for InFlight<'_> {
    fn drop(&mut self) {
        self.0.set(self.0.get() - 1);
    }
}

fn attempt(counter: &Cell<usize>) -> Result<(), &'static str> {
    counter.set(counter.get() + 1);
    let _guard = InFlight(counter);
    Err("delivery rejected")
}

fn main() {
    let counter = Cell::new(0);
    assert_eq!(attempt(&counter), Err("delivery rejected"));
    assert_eq!(counter.get(), 0);
}
~~~

~~~rust
use std::cell::RefCell;

type Log = RefCell<Vec<&'static str>>;
struct Trace<'a>(&'a Log, &'static str);

impl Trace<'_> {
    fn missing(&self) -> Option<()> {
        None
    }
}

impl Drop for Trace<'_> {
    fn drop(&mut self) {
        self.0.borrow_mut().push(self.1);
    }
}

fn main() {
    let log = Log::default();
    {
        let _first = Trace(&log, "first");
        let _second = Trace(&log, "second");
        if let Some(()) = Trace(&log, "test").missing() {
            unreachable!();
        } else {
            log.borrow_mut().push("else");
        }
        assert_eq!(*log.borrow(), ["test", "else"]);
    }
    assert_eq!(*log.borrow(), ["test", "else", "second", "first"]);
}
~~~

~~~rust,compile_fail,E0509
struct Pending {
    writer: Option<Vec<u8>>,
}

impl Drop for Pending {
    fn drop(&mut self) {}
}

fn finish(pending: Pending) -> Option<Vec<u8>> {
    pending.writer
}

fn main() {
    let _ = finish(Pending { writer: Some(vec![]) });
}
~~~

~~~rust
use std::cell::Cell;

struct Pending<'a> {
    writer: Option<Vec<u8>>,
    discarded: &'a Cell<usize>,
}

impl Pending<'_> {
    fn finish(mut self) -> Vec<u8> {
        self.writer.take().expect("pending writer")
    }
}

impl Drop for Pending<'_> {
    fn drop(&mut self) {
        if self.writer.is_some() {
            self.discarded.set(self.discarded.get() + 1);
        }
    }
}

fn main() {
    let discarded = Cell::new(0);
    let pending = Pending { writer: Some(vec![3]), discarded: &discarded };
    assert_eq!(pending.finish(), [3]);
    assert_eq!(discarded.get(), 0);

    {
        let _pending = Pending { writer: Some(vec![7]), discarded: &discarded };
    }
    assert_eq!(discarded.get(), 1);
}
~~~
