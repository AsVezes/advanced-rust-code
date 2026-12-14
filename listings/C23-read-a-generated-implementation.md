~~~rust,compile_fail,E0599
use std::marker::PhantomData;

struct LocalOnly;

#[derive(Clone)]
struct Marker<T>(PhantomData<T>);

fn main() {
    let marker = Marker::<LocalOnly>(PhantomData);
    let _ = marker.clone();
}
~~~

~~~rust
use std::marker::PhantomData;

struct LocalOnly;
struct Marker<T>(PhantomData<T>);

impl<T> Clone for Marker<T> {
    fn clone(&self) -> Self {
        Self(PhantomData)
    }
}

fn main() {
    let marker = Marker::<LocalOnly>(PhantomData);
    let _ = marker.clone();
}
~~~

~~~rust,compile_fail,E0119
#[derive(Clone)]
struct Version(u8);

impl Clone for Version {
    fn clone(&self) -> Self { Self(self.0) }
}

fn main() {}
~~~
