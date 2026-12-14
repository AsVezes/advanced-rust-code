~~~text
#![no_std]
#![forbid(unsafe_code)]

#[derive(Debug, PartialEq, Eq)]
pub enum LengthError {
    Empty,
    Limit,
}

pub fn length(bytes: [u8; 2], limit: u16) -> Result<u16, LengthError> {
    let size = u16::from_be_bytes(bytes);
    if size == 0 {
        return Err(LengthError::Empty);
    }
    if size > limit {
        return Err(LengthError::Limit);
    }
    Ok(size)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn wire_boundary() {
        assert_eq!(length([1, 0], 256), Ok(256));
        assert_eq!(length([1, 0], 255), Err(LengthError::Limit));
        assert_eq!(length([0, 0], 0), Err(LengthError::Empty));
    }
}
~~~
