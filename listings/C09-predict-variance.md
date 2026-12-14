~~~rust
fn shorten<'short, 'long: 'short>(text: &'long str) -> &'short str {
    text
}

fn main() {
    let text = String::from("lab");
    assert_eq!(shorten(&text), "lab");
}
~~~

~~~rust,compile_fail,lifetime may not live long enough
fn shorten_slot<'short, 'long: 'short>(
    slot: &'short mut &'long str,
) -> &'short mut &'short str {
    slot
}

fn main() {}
~~~

~~~rust
fn widen_requirement<'short, 'long: 'short>(
    accepts_short: fn(&'short str) -> bool,
) -> fn(&'long str) -> bool {
    accepts_short
}

fn shorten_result<'short, 'long: 'short>(
    returns_long: fn() -> &'long str,
) -> fn() -> &'short str {
    returns_long
}

fn has_text(s: &str) -> bool {
    !s.is_empty()
}

fn fixed() -> &'static str {
    "lab"
}

fn local_test<'a>(text: &'a str) {
    let test_static: fn(&'static str) -> bool =
        widen_requirement(has_text as fn(&'a str) -> bool);
    assert!(test_static("sample"));
    let get_local: fn() -> &'a str = shorten_result(fixed);
    assert_eq!(get_local().len(), text.len());
}

fn main() {
    local_test(&String::from("new"));
}
~~~

~~~rust
use std::{marker::PhantomData, rc::Rc};

struct Key<T>(usize, PhantomData<fn(T) -> T>);

fn require_send<T: Send>(_: T) {}

fn main() {
    let key = Key::<Rc<u8>>(7, PhantomData);
    assert_eq!(key.0, 7);
    require_send(key);
}
~~~

~~~rust,compile_fail,E0277
use std::{marker::PhantomData, rc::Rc};

struct Owner<T>(PhantomData<T>);

fn require_send<T: Send>(_: T) {}

fn main() {
    require_send(Owner::<Rc<u8>>(PhantomData));
}
~~~

~~~rust,compile_fail,E0597
use std::marker::PhantomData;

struct Ticket<'a>(PhantomData<&'a str>);

impl Drop for Ticket<'_> {
    fn drop(&mut self) {}
}

fn ticket(_: &str) -> Ticket<'_> {
    Ticket(PhantomData)
}

fn main() {
    let _ticket;
    {
        let name = String::from("lab");
        _ticket = ticket(&name);
    }
}
~~~

~~~rust
fn shorten_outer<'outer, 'inner>(
    value: &'outer mut &'inner str,
    _: &'outer (),
) -> &'outer mut &'inner str {
    value
}

fn main() {
    let backing = String::from("sensor");
    let mut value = backing.as_str();
    let first = ();
    {
        let second = ();
        *shorten_outer(&mut value, &second) = "fixed";
    }
    *shorten_outer(&mut value, &first) = backing.as_str();
    assert_eq!(value, "sensor");
}
~~~
