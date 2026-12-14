/// The first stage recognizes the frame prefix. It leaves payload reads to callers.
#[derive(Debug, PartialEq, Eq)]
pub enum HeaderError {
    Empty,
    TooLarge { declared: usize, limit: usize },
}

/// Decode a two-byte unsigned big-endian length and check the configured limit.
pub fn payload_length(prefix: [u8; 2], limit: usize) -> Result<usize, HeaderError> {
    let declared = usize::from(u16::from_be_bytes(prefix));
    if declared == 0 {
        return Err(HeaderError::Empty);
    }
    if declared > limit {
        return Err(HeaderError::TooLarge { declared, limit });
    }
    Ok(declared)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn valid_limit_includes_the_boundary() {
        assert_eq!(payload_length([0, 3], 3), Ok(3));
    }

    #[test]
    fn empty_and_oversize_headers_are_distinct() {
        assert_eq!(payload_length([0, 0], 3), Err(HeaderError::Empty));
        assert_eq!(
            payload_length([1, 0], 4),
            Err(HeaderError::TooLarge {
                declared: 256,
                limit: 4,
            })
        );
    }
}
