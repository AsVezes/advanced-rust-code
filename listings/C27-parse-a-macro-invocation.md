~~~{.rust .reader-append data-path="macros/src/lib.rs"}
#[proc_macro]
pub fn field_names(input: TokenStream) -> TokenStream {
    let names = parse_macro_input!(input with Punctuated::<Ident, Token![,]>::parse_terminated);
    let mut seen = HashSet::new();
    let mut literals = Vec::new();
    for name in names {
        let literal = LitStr::new(&name.to_string(), name.span());
        if let Err(error) = insert_unique_label(&mut seen, &literal) {
            return error.to_compile_error().into();
        }
        literals.push(literal);
    }
    quote!({
        let fields: &'static [&'static str] = &[#(#literals),*];
        fields
    })
    .into()
}
~~~

~~~rust
use sensor_ingest::field_names;

fn main() {
    let fields: &'static [&'static str] = field_names!(sensor, value,);
    assert_eq!(fields, ["sensor", "value"]);
}
~~~

~~~rust,compile_fail,duplicate field label
use sensor_ingest::field_names;

fn main() {
    let _ = field_names!(sensor, sensor);
}
~~~

~~~rust,compile_fail,expected identifier
use sensor_ingest::field_names;

fn main() {
    let _ = field_names!(sensor,,);
}
~~~

~~~rust
use sensor_ingest::field_names;

const EMPTY: &[&str] = field_names!();
const ONE: &[&str] = field_names!(sensor,);

fn main() {
    let fields = ["caller"];
    assert_eq!(field_names!(fields, value), ["fields", "value"]);
    assert_eq!(fields, ["caller"]);
    assert_eq!(EMPTY.len(), 0);
    assert_eq!(ONE, ["sensor"]);
    assert_eq!(field_names!(r#type, sensor), ["r#type", "sensor"]);
}
~~~
