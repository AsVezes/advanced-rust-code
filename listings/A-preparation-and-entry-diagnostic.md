~~~rust
#[derive(Debug, PartialEq, Eq)]
pub struct TooShort;

pub fn prefix(bytes: &[u8]) -> Result<&[u8], TooShort> {
    bytes.get(..2).ok_or(TooShort)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn empty_is_an_error() {
        assert_eq!(prefix(&[]), Err(TooShort));
    }

    #[test]
    fn exact_boundary() {
        assert_eq!(prefix(&[3, 7]), Ok(&[3, 7][..]));
    }

    #[test]
    fn longer_input_is_borrowed() {
        let bytes = [3, 7, 9];
        let view = prefix(&bytes).unwrap();
        assert_eq!(view, &[3, 7]);
        assert_eq!(view.as_ptr(), bytes.as_ptr());
    }
}
~~~

~~~text
fn main() {
    let mut bytes = vec![3, 7];
    let view = entry_probe::prefix(&bytes).unwrap();
    bytes.push(9);
    println!("{view:?}");
}
~~~
