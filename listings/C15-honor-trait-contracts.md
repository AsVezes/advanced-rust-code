~~~rust
use std::borrow::Borrow;
use std::collections::HashMap;

#[derive(PartialEq, Eq, Hash)]
struct SensorId(String);

impl Borrow<str> for SensorId {
    fn borrow(&self) -> &str {
        &self.0
    }
}

fn main() {
    let mut readings = HashMap::new();
    readings.insert(SensorId("north".into()), -2);
    assert_eq!(readings.get("north"), Some(&-2));
}
~~~

~~~rust
use std::{borrow::Borrow, collections::{BTreeSet, HashMap}, cmp::Ordering};

#[derive(Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
struct SensorId(String);

impl TryFrom<&str> for SensorId {
    type Error = &'static str;

    fn try_from(text: &str) -> Result<Self, Self::Error> {
        if text.is_empty() || !text.bytes().all(|b| b.is_ascii_alphanumeric()) {
            return Err("expected a nonempty ASCII identifier");
        }
        Ok(Self(text.to_ascii_lowercase()))
    }
}

impl Borrow<str> for SensorId {
    fn borrow(&self) -> &str { self.0.as_str() }
}

fn lookup(readings: &HashMap<SensorId, i32>, raw: &str) -> Option<i32> {
    let query = SensorId::try_from(raw).ok()?;
    readings.get(&query).copied()
}

fn main() {
    let upper = SensorId::try_from("North").unwrap();
    let lower = SensorId::try_from("north").unwrap();
    assert_eq!(upper, lower);
    assert_eq!(upper.cmp(&lower), Ordering::Equal);

    let mut sorted = BTreeSet::new();
    assert!(sorted.insert(upper));
    assert!(!sorted.insert(SensorId::try_from("NORTH").unwrap()));
    assert!(sorted.insert(SensorId::try_from("south").unwrap()));

    let readings = HashMap::from([(lower, -2)]);
    assert_eq!(readings.get("north"), Some(&-2));
    assert_eq!(readings.get("North"), None);
    assert_eq!(lookup(&readings, "North"), Some(-2));
    assert_eq!(lookup(&readings, "N-rth"), None);
}
~~~

~~~rust
struct Names(Vec<String>);

impl IntoIterator for Names {
    type Item = String;
    type IntoIter = std::vec::IntoIter<String>;
    fn into_iter(self) -> Self::IntoIter { self.0.into_iter() }
}

impl<'a> IntoIterator for &'a Names {
    type Item = &'a String;
    type IntoIter = std::slice::Iter<'a, String>;
    fn into_iter(self) -> Self::IntoIter { self.0.iter() }
}

fn main() {
    let names = Names(vec!["north".into(), "south".into()]);
    assert_eq!((&names).into_iter().map(String::len).sum::<usize>(), 10);
    let retained: Vec<String> = names.into_iter().collect();
    assert_eq!(retained, ["north", "south"]);
}
~~~

~~~rust
use std::{borrow::Borrow, collections::hash_map::DefaultHasher, hash::{Hash, Hasher}};

#[derive(PartialEq, Eq, Hash)]
struct Key(String);

impl Borrow<str> for Key {
    fn borrow(&self) -> &str { &self.0 }
}

fn hash(value: &(impl Hash + ?Sized)) -> u64 {
    let mut state = DefaultHasher::new();
    value.hash(&mut state);
    state.finish()
}

fn main() {
    let left = Key("roof".to_owned());
    let right = Key("roof".to_owned());
    let view: &str = right.borrow();
    assert!(left == right);
    assert_eq!(hash(&left), hash(view));
}
~~~
