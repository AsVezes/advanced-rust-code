use catalog_consolidator::{Config, Error, Row, consolidate};

use std::process::ExitCode;

fn main() -> ExitCode {
    let mut args = std::env::args().skip(1);
    let version = args.next().unwrap_or_else(|| "v1".into());
    let cancel = args.next().as_deref() == Some("--cancel");
    let config = match Config::parse(&version) {
        Ok(config) => config,
        Err(error) => {
            eprintln!("configuration rejected: {error:?}");
            return ExitCode::from(2);
        }
    };
    let first = [
        Row { supplier: "A", sku: "X", cents: 125 },
        Row { supplier: "B", sku: "X", cents: 210 },
    ];
    let second = [Row { supplier: "A", sku: "X", cents: 130 }];
    match consolidate(&[&first, &second], &config, |count| cancel && count > 0) {
        Ok(report) => {
            for ((supplier, sku), prices) in report {
                let conflict = prices.len() > 1;
                println!("{supplier}/{sku} {prices:?} conflict={conflict}");
            }
            ExitCode::SUCCESS
        }
        Err(Error::Cancelled) => {
            eprintln!("cancelled; no completed report");
            ExitCode::from(130)
        }
        Err(error) => {
            eprintln!("catalog import failed: {error:?}");
            ExitCode::FAILURE
        }
    }
}
