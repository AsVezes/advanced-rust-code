#![forbid(unsafe_code)]

use std::{collections::{BTreeMap, BTreeSet}, thread};

#[derive(Clone, Copy)]
pub struct Row<'a> {
    pub supplier: &'a str,
    pub sku: &'a str,
    pub cents: u32,
}

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    InvalidRow,
    UnknownVersion,
    InvalidWorkers,
    Cancelled,
    WorkerPanicked,
}

pub struct Config {
    workers: usize,
}

impl Config {
    pub fn parse(text: &str) -> Result<Self, Error> {
        if text == "v1" {
            return Ok(Self { workers: 1 });
        }
        let count = text.strip_prefix("v2:").ok_or(Error::UnknownVersion)?;
        let workers = count.parse().map_err(|_| Error::InvalidWorkers)?;
        if !(1..=8).contains(&workers) {
            return Err(Error::InvalidWorkers);
        }
        Ok(Self { workers })
    }
}

pub type Report = BTreeMap<(String, String), BTreeSet<u32>>;

fn summarize(batch: &[Row<'_>]) -> Result<Report, Error> {
    let mut report = Report::new();
    for row in batch {
        if row.supplier.is_empty() || row.sku.is_empty() {
            return Err(Error::InvalidRow);
        }
        report.entry((row.supplier.to_owned(), row.sku.to_owned()))
            .or_default()
            .insert(row.cents);
    }
    Ok(report)
}

/// Cancellation is sampled between completed waves of whole batches.
/// Only a successful result represents a complete report.
pub fn consolidate(
    batches: &[&[Row<'_>]],
    config: &Config,
    mut cancelled: impl FnMut(usize) -> bool,
) -> Result<Report, Error> {
    let mut result = Report::new();
    let mut completed = 0;
    for wave in batches.chunks(config.workers) {
        if cancelled(completed) {
            return Err(Error::Cancelled);
        }
        let reports = if config.workers == 1 {
            vec![summarize(wave[0])]
        } else {
            thread::scope(|scope| {
                let handles: Vec<_> = wave.iter()
                    .map(|batch| scope.spawn(|| summarize(batch)))
                    .collect();
                handles.into_iter()
                    .map(|handle| handle.join().unwrap_or(Err(Error::WorkerPanicked)))
                    .collect()
            })
        };

        for report in reports {
            for (key, prices) in report? {
                result.entry(key).or_default().extend(prices);
            }
        }
        completed += wave.len();
    }

    if cancelled(completed) {
        Err(Error::Cancelled)
    } else {
        Ok(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const FIRST: [Row<'static>; 2] = [
        Row { supplier: "A", sku: "X", cents: 125 },
        Row { supplier: "B", sku: "X", cents: 210 },
    ];
    const SECOND: [Row<'static>; 2] = [
        Row { supplier: "A", sku: "X", cents: 130 },
        Row { supplier: "A", sku: "X", cents: 125 },
    ];

    #[test]
    fn reports_conflicts_without_overwriting_or_repeating_prices() {
        let expected = BTreeMap::from([
            (("A".into(), "X".into()), BTreeSet::from([125, 130])),
            (("B".into(), "X".into()), BTreeSet::from([210])),
        ]);
        let single = Config::parse("v1").unwrap();
        let parallel = Config::parse("v2:2").unwrap();
        assert_eq!(consolidate(&[&FIRST, &SECOND], &single, |_| false).unwrap(), expected);
        assert_eq!(consolidate(&[&SECOND, &FIRST], &parallel, |_| false).unwrap(), expected);
    }

    #[test]
    fn cancellation_and_configuration_errors_are_typed() {
        let single = Config::parse("v1").unwrap();
        assert_eq!(consolidate(&[&FIRST, &SECOND], &single, |done| done == 1),
            Err(Error::Cancelled));
        assert!(matches!(Config::parse("v2:0"), Err(Error::InvalidWorkers)));
        assert!(matches!(Config::parse("v3"), Err(Error::UnknownVersion)));
    }
}
