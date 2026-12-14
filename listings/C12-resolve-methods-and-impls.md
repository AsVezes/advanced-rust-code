~~~rust,compile_fail,E0117
impl From<Vec<u8>> for String {
    fn from(bytes: Vec<u8>) -> Self {
        String::from_utf8_lossy(&bytes).into_owned()
    }
}

fn main() {}
~~~

~~~rust
struct LossyText(String);

impl From<Vec<u8>> for LossyText {
    fn from(bytes: Vec<u8>) -> Self {
        Self(String::from_utf8_lossy(&bytes).into_owned())
    }
}

fn main() {
    assert_eq!(LossyText::from(vec![b'a', 0xff]).0, "a�");
}
~~~

~~~rust,compile_fail,E0210
struct Local;

impl<T> From<Local> for T {
    fn from(_: Local) -> T {
        unreachable!()
    }
}

fn main() {}
~~~

~~~rust
struct Local(&'static str);

impl From<Box<Local>> for String {
    fn from(value: Box<Local>) -> Self {
        value.0.to_owned()
    }
}

fn main() {
    assert_eq!(String::from(Box::new(Local("lab"))), "lab");
}
~~~

~~~rust,compile_fail,E0119
trait Emit {}

impl<T: std::fmt::Display> Emit for T {}
impl Emit for String {}

fn main() {}
~~~

~~~rust,compile_fail,E0034
trait Plain {
    fn emit(&self) -> &'static str;
}

trait Tagged {
    fn emit(&self) -> &'static str;
}

struct Reading;

impl Plain for Reading {
    fn emit(&self) -> &'static str { "lab" }
}

impl Tagged for Reading {
    fn emit(&self) -> &'static str { "sensor:lab" }
}

fn main() {
    let reading = Box::new(Reading);
    let _ = reading.emit();
}
~~~

~~~rust
struct Buffer(u8);

impl Buffer {
    fn stamp(&mut self) -> u8 {
        self.0 += 1;
        self.0
    }
}

trait Observe {
    fn stamp(&self) -> u8;
}

impl Observe for Buffer {
    fn stamp(&self) -> u8 {
        self.0
    }
}

fn main() {
    let mut buffer = Buffer(3);
    assert_eq!(buffer.stamp(), 3);
    assert_eq!(Buffer::stamp(&mut buffer), 4);
    assert_eq!(<Buffer as Observe>::stamp(&buffer), 4);
}
~~~
