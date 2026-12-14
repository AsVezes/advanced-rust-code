~~~rust
use std::cell::{Cell, OnceCell, RefCell};
use std::rc::Rc;

fn main() {
    let hits = Cell::new(0);
    hits.set(hits.get() + 1);

    let name = OnceCell::new();
    assert_eq!(*name.get_or_init(|| "temperature"), "temperature");

    let cache = Rc::new(RefCell::new(vec![4]));
    let observer = Rc::downgrade(&cache);
    {
        let read = cache.borrow();
        assert_eq!(read[0], 4);
        assert!(cache.try_borrow_mut().is_err());
    }
    cache.try_borrow_mut().unwrap().push(7);
    assert_eq!(cache.borrow().as_slice(), &[4, 7]);
    drop(cache);
    assert!(observer.upgrade().is_none());
    assert_eq!(hits.get(), 1);
}
~~~

~~~rust
use std::cell::RefCell;
use std::rc::{Rc, Weak};

#[derive(Default)]
struct Node {
    child: RefCell<Option<Rc<Node>>>,
    parent: RefCell<Weak<Node>>,
}

fn main() {
    let root = Rc::new(Node::default());
    let child = Rc::new(Node::default());

    *root.child.borrow_mut() = Some(Rc::clone(&child));
    *child.parent.borrow_mut() = Rc::downgrade(&root);
    assert_eq!(Rc::strong_count(&root), 1);
    assert_eq!(Rc::strong_count(&child), 2);
    assert!(child.parent.borrow().upgrade().is_some());

    drop(root);
    assert_eq!(Rc::strong_count(&child), 1);
    assert!(child.parent.borrow().upgrade().is_none());
}
~~~

~~~rust
use std::cell::RefCell;

fn inspect(counter: &RefCell<u32>, observe: impl FnOnce(u32)) {
    let snapshot = *counter.borrow();
    observe(snapshot);
}

fn main() {
    let counter = RefCell::new(3);
    inspect(&counter, |snapshot| {
        assert_eq!(snapshot, 3);
        *counter.try_borrow_mut().expect("callback can reenter") += 1;
    });
    assert_eq!(*counter.borrow(), 4);
}
~~~
