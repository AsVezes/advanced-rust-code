~~~rust
#[derive(Debug, PartialEq, Eq)]
struct Attempt {
    operation: u64,
    submitted: u64,
    admitted: u64,
    started: u64,
    ended: u64,
    outcome: &'static str,
}

fn main() {
    let slow = Attempt {
        operation: 41, submitted: 3, admitted: 10, started: 32, ended: 35, outcome: "accepted",
    };
    let failed = Attempt {
        operation: 42, submitted: 36, admitted: 37, started: 38, ended: 47, outcome: "sink_io",
    };

    for attempt in [&slow, &failed] {
        let admission = attempt.admitted - attempt.submitted;
        let queue = attempt.started - attempt.admitted;
        let service = attempt.ended - attempt.started;
        println!("op={} admission={} queue={} service={} outcome={}",
            attempt.operation, admission, queue, service, attempt.outcome);
    }

    assert_eq!((slow.admitted - slow.submitted, slow.started - slow.admitted,
        slow.ended - slow.started), (7, 22, 3));
    assert_eq!(failed.outcome, "sink_io");
}
~~~
