use sensor_ingest::payload_length;

fn main() {
    println!("{:?}", payload_length([0, 3], 8));
    println!("{:?}", payload_length([0, 9], 8));
}
